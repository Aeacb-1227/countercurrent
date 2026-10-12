"""Bounded multi-round full-team optimization over a declared research battery.

Search feedback comes only from discovery scenarios. Holdout is a separate call
with frozen policies. No ownership, popularity or observed human prior is loaded.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from itertools import combinations
from random import Random

from .experiment_cache import dependencies, digest
from .experiments import (check_cancelled, count, experiment_request, obj,
                          parse_team, policy_names, review_candidates, form_coverage,
                          search_candidates, source_pool, species_key, team_json)


class MemoryCells:
    """Reuse cells across rounds even when no persistent private cache is supplied."""
    def __init__(self):
        self.cells = {}
        self.hits = self.misses = 0

    def get(self, key):
        if key in self.cells:
            self.hits += 1
            return self.cells[key]
        self.misses += 1

    def put(self, key, value):
        self.cells[key] = value


def satisfies(team, original, anchors, locks):
    if any(team[i] != original[i] for i in locks):
        return False
    for anchor in anchors:
        matches = [(i, b) for i, b in enumerate(team) if b.species_id == anchor["species_id"]]
        if not matches:
            return False
        i, build = matches[0]
        if "slot" in anchor and i != anchor["slot"]:
            return False
        if "fast_move" in anchor and build.fast_move != anchor["fast_move"]:
            return False
        required = set(anchor.get("charged_moves", []))
        if not required <= set(build.charged_moves):
            return False
        if (anchor.get("lock_moves") or "ivs" in anchor) and required != set(build.charged_moves):
            return False
        if "ivs" in anchor and build.ivs != tuple(anchor["ivs"]):
            return False
    return True


def mutate(catalog, parent, groups, rng):
    """One source-valid edit, without enumerating a huge replacement product."""
    kind = rng.choice(("order", "fast", "charged", "species") if groups else
                      ("order", "fast", "charged"))
    team = list(parent)
    slot = rng.randrange(3)
    member = team[slot]
    species = catalog.species[member.species_id]
    if kind == "order":
        rng.shuffle(team)
    elif kind == "fast":
        team[slot] = replace(member, fast_move=rng.choice(sorted(set(species["fastMoves"]))))
    elif kind == "charged":
        charges = sorted(set(species["chargedMoves"]))
        choices = [(x,) for x in charges] + list(combinations(charges, 2))
        team[slot] = replace(member, charged_moves=rng.choice(choices))
    else:
        others = {species_key(catalog, b) for i, b in enumerate(parent) if i != slot}
        dexes = [dex for dex in groups if dex not in others]
        if dexes:
            # Equal eligibility of distinct species, then of its source loadouts.
            team[slot] = rng.choice(groups[rng.choice(dexes)])
    return tuple(team), kind


def optimize_request(catalog, payload, *, cache=None, progress=None, cancelled=None, prepared_pool=None):
    obj(payload, {"experiment", "rounds", "beam_width"}, {"experiment"})
    request = deepcopy(payload["experiment"])
    if type(request) is not dict:
        raise ValueError("experiment must be an ordinary search or review request")
    obj(request, {"mode", "format_id", "cp_cap", "team", "anchors", "locked_slots",
                  "candidate_species", "max_candidates", "search_seed", "scenarios",
                  "own_policies", "opponent_policies", "seeds", "max_turns", "max_battles", "sampling", "prior_forms"},
        {"mode", "format_id", "scenarios"})
    mode = request["mode"]
    if mode not in {"review", "search"}:
        raise ValueError("Optimization requires search or review mode")
    if mode == "search" and any(k in request for k in ("team", "locked_slots")):
        raise ValueError("Search cannot take a submitted team")
    if mode == "review" and ("team" not in request or "anchors" in request):
        raise ValueError("Review requires a team and uses locked_slots, not anchors")
    if mode == "review" and any(field in request for field in ("sampling", "prior_forms")):
        raise ValueError("sampling and prior_forms apply only to open/anchored search")
    rounds = count(payload.get("rounds", 3), 1, 10, "rounds")
    beam = count(payload.get("beam_width", 3), 1, 20, "beam_width")
    limit = count(request.get("max_candidates", 12), 1, 200, "max_candidates")
    seed = count(request.get("search_seed", 0), 0, 2**31 - 1, "search_seed")
    budget = count(request.get("max_battles", 5000), 1, 100000, "max_battles")
    if request.get("cp_cap", 1500) != 1500 or type(request.get("cp_cap", 1500)) is not int:
        raise ValueError("Only the explicit 1500-CP research adapter is supported")
    count(request.get("max_turns", 900), 1, 1800, "max_turns")
    # Validate common battery fields before source enumeration. The experiment
    # evaluator still performs its complete validation at execution.
    from .experiments import parse_scenarios
    scenarios = parse_scenarios(catalog, request["scenarios"])
    own = policy_names(request.get("own_policies", ["protect_cheap", "bank_then_throw"]))
    opposing = policy_names(request.get("opponent_policies", ["protect_cheap", "preserve_expensive"]))
    seeds = request.get("seeds", [0, 1])
    if (type(seeds) is not list or not 1 <= len(seeds) <= 20 or
            any(type(s) is not int for s in seeds) or len(set(seeds)) != len(seeds)):
        raise ValueError("seeds must be 1..20 distinct integers")
    for s in seeds:
        count(s, 0, 2**31 - 1, "chance seed")
    unit = len(scenarios) * len(own) * len(opposing) * len(seeds) * 2
    # Cumulative reevaluations hit the cell cache but still count against the
    # workload budget. Never silently shrink the requested scenario/policy set.
    targets = sorted({max(1, (limit * i + rounds - 1) // rounds) for i in range(1, rounds + 1)})
    deps = dependencies(catalog)
    cache = cache if cache is not None else MemoryCells()
    pool = ((prepared_pool if prepared_pool is not None else source_pool(catalog, request.get("candidate_species"), cancelled=cancelled))
            if mode == "search" or "candidate_species" in request else ({}, []))
    initial = {**request, "max_candidates": targets[0]}
    if mode == "search":
        # Check the complete candidate allowance before dividing it into rounds.
        # A tractable declared space needs one exhaustive evaluation, not repeated
        # stochastic proposals and cumulative reevaluations of partial samples.
        teams, initial_coverage = search_candidates(catalog, request, cancelled=cancelled, prepared_pool=pool)
        if initial_coverage["exhaustive_in_declared_modelable_pool"]:
            targets = [len(teams)]
        else:
            teams = teams[:targets[0]]
            initial_coverage["evaluated_candidate_teams"] = len(teams)
            initial_coverage["form_coverage"] = form_coverage(catalog, teams, pool[1], anchors=request.get("anchors", []),
                                                           previous_forms=request.get("prior_forms", []))
    else:
        teams, initial_coverage = review_candidates(catalog, initial, cancelled=cancelled,
                                                    replacement_groups=pool[0])
    planned = sum(targets) * unit
    if planned > budget:
        raise ValueError(f"Optimization plans at most {planned} cell visits, exceeding max_battles={budget}")
    original = teams[0]
    anchors, locks = request.get("anchors", []), request.get("locked_slots", [])
    seen = set(teams)
    lineage = {digest(team_json(t)): {"round": 1, "kind": "initial", "parent": None} for t in teams}
    rng = Random(seed)
    visits = 0
    history = []
    report = None
    stop = ("declared_modelable_pool_exhausted" if mode == "search" and
            initial_coverage["exhaustive_in_declared_modelable_pool"] else "candidate_budget")
    for generation, target in enumerate(targets, 1):
        check_cancelled(cancelled)
        if report is not None and initial_coverage.get("exhaustive_in_declared_modelable_pool"):
            stop = "declared_modelable_pool_exhausted"
            break
        attempted = 0
        if report is not None:
            parents = [parse_team(catalog, row["team"]) for row in report["results"][:beam]]
            # Fresh source-wide starts on every round of open/core search reduce
            # dependence on the current beam. They use the original constraints.
            restarts = []
            if mode == "search":
                restarts, _ = search_candidates(catalog, {**request, "max_candidates": max(1, target - len(teams)),
                    "search_seed": (seed + generation) % (2**31)}, cancelled=cancelled, prepared_pool=pool,
                    previous_forms=[member.species_id for team in teams for member in team])
            while len(teams) < target and attempted < limit * 100:
                check_cancelled(cancelled)
                attempted += 1
                parent = parents[(attempted - 1) % len(parents)]
                if restarts and attempted % 2 == 0:
                    candidate, kind, parent_id = restarts.pop(), "restart", None
                else:
                    candidate, kind = mutate(catalog, parent, pool[0], rng)
                    parent_id = digest(team_json(parent))
                if candidate in seen or not satisfies(candidate, original, anchors, locks):
                    continue
                seen.add(candidate)
                teams.append(candidate)
                lineage[digest(team_json(candidate))] = {"round": generation, "kind": kind, "parent": parent_id}
            if len(teams) == len(report["results"]):
                stop = "no_new_candidate_within_proposal_budget"
                break
        # Evaluate every retained candidate under an identical complete battery.
        # Explicit alternatives prevent a second, hidden candidate generator.
        evaluation = {k: v for k, v in request.items() if k not in
                      {"anchors", "locked_slots", "candidate_species", "team", "max_candidates", "mode", "sampling", "prior_forms"}}
        evaluation.update(mode="review", team=team_json(original),
                          alternatives=[team_json(t) for t in teams[1:]], max_candidates=len(teams))
        offset = visits
        report = experiment_request(catalog, evaluation, cache=cache,
            cancelled=cancelled, progress=(lambda done, total: progress(offset + done, planned)) if progress else None)
        visits += report["battery_cells"]
        best = report["results"][0]
        history.append({"round": generation, "retained_candidates": len(teams), "proposal_attempts": attempted,
                        "best_team_id": best["team_id"], "selected_policy": best["best_tested_policy"],
                        "robust_lower_bound": best["robust_tested_policy_lower_bound"],
                        "utility_bounds": best["battery_utility_bounds"]})
    if dependencies(catalog) != deps:
        raise ValueError("Dependencies changed during optimization")
    if mode == "search":
        report["original_team_id"] = None
        for row in report["results"]:
            row.pop("paired_delta_bounds_vs_original_same_policy", None)
    for row in report["results"]:
        row["search_lineage"] = lineage[row["team_id"]]
        row["edit"] = {"kind": "original" if mode == "review" and row["team_id"] == report["original_team_id"]
                       else "adaptive_search_hypothesis"}
    report["coverage"] = {"method": "bounded_multiround_full_team_search", "evaluated_candidate_teams": len(teams),
        "exhaustive_in_declared_modelable_pool": initial_coverage.get("exhaustive_in_declared_modelable_pool", False),
        "initial_coverage": initial_coverage, "all_IVs_searched": False,
        "replacement_pool_census": pool[1] if mode == "review" else []}
    if mode == "search":
        report["coverage"]["form_coverage"] = form_coverage(catalog, teams, pool[1], anchors=anchors,
                                                         previous_forms=request.get("prior_forms", []))
    report["optimization"] = {"request": deepcopy(payload), "history": history, "lineage": lineage,
        "rounds_completed": len(history), "stop_reason": stop, "cell_visits_including_cache_reuse": visits,
        "planned_cell_visit_bound": planned, "unique_declared_cells": len(teams) * unit,
        "holdout_used_for_selection": False, "global_optimality_verified": False}
    report["limits"].append("Teams and policies were selected repeatedly on discovery data; frozen later evaluation is still required.")
    if progress:
        progress(visits, visits)
    return report


def main(argv=None):
    import argparse
    import json
    from pathlib import Path
    from .catalog import Catalog
    from .experiment_cache import ExperimentCache
    parser = argparse.ArgumentParser(description="Multi-round full-team research optimization")
    parser.add_argument("--request", required=True)
    parser.add_argument("--db", default=str(Path.home() / ".cache/countercurrent/experiments.sqlite3"))
    args = parser.parse_args(argv)
    with ExperimentCache(args.db) as cache:
        result = optimize_request(Catalog.pinned(), json.loads(Path(args.request).read_text()), cache=cache)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()

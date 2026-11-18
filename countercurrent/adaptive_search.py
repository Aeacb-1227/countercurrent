"""Bounded multi-round full-team optimization over a declared research battery.

Search feedback comes only from discovery scenarios. Holdout is a separate call
with frozen policies. No ownership, popularity or observed human prior is loaded.
"""
from __future__ import annotations

from copy import deepcopy
from collections import Counter
from dataclasses import replace
from itertools import combinations
from random import Random

from .experiment_cache import dependencies, digest
from .catalog import Catalog, load_reference_cpm
from . import best_combo
from .experiments import (DEFAULT_OPPONENT_POLICIES, own_policy_names, battle_budget, check_cancelled, count, experiment_request, obj,
                          parse_team, policy_names, review_candidates, form_coverage, modeled_member, parse_request_scenarios,
                          search_candidates, source_pool, species_key, team_json)
from research_engine.battle_state_core import SpecialMechanicRequired
from .search_proposals import neighborhoods, proposal_strategy, recombine, select_parents
from .rulesets import preflight_own_forms, filter_pool, require_released, ruleset_preflight, is_mega_form
from .strategy_space import battle_charge_moves, charge_masks, mask_count_bound, strategy_mode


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


def satisfies(team, original, anchors, locks, catalog=None):
    if sum(b.level is not None and b.level > 50 for b in team) > 1:
        return False
    if catalog is not None and sum(is_mega_form(catalog.species[b.species_id]) for b in team) > 1:
        return False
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
        if (anchor.get("lock_moves") or ("ivs" in anchor and "charged_moves" in anchor and
                                        "fast_move" in anchor)) and required != set(build.charged_moves):
            return False
        if "ivs" in anchor and build.ivs != tuple(anchor["ivs"]):
            return False
        if "level" in anchor and build.level != anchor["level"]:
            return False
        if "mega_level" in anchor and build.mega_level != anchor["mega_level"]:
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
    catalog = Catalog.snapshot(catalog)
    payload = deepcopy(payload)
    obj(payload, {"experiment", "rounds", "beam_width", "proposal_strategy", "initial_teams",
                  "finalist_movesets_per_member", "finalist_pruning"}, {"experiment"})
    strategy = proposal_strategy(payload.get("proposal_strategy", "random"))
    request = deepcopy(payload["experiment"])
    if type(request) is not dict:
        raise ValueError("experiment must be an ordinary search or review request")
    if best_combo.enabled(request):
        count(payload.get("rounds", 3), 1, 10, "rounds")
        count(payload.get("beam_width", 3), 1, 20, "beam_width")
        if count(payload.get("finalist_movesets_per_member", 0), 0, 10, "finalist_movesets_per_member"):
            raise ValueError("Use best_combo=false to run legacy finalist equipment comparisons")
        prune = payload.get("finalist_pruning", True)
        if type(prune) is not bool:
            raise ValueError("finalist_pruning must be boolean")
        if "initial_teams" in payload and payload["initial_teams"] is None:
            raise ValueError("initial_teams must contain exact best-combo teams")
        if "initial_teams" in payload:
            request["initial_teams"] = payload["initial_teams"]
        if "finalist_pruning" in payload:
            request["best_combo_pruning"] = prune
        report = experiment_request(catalog, request, cache=cache, progress=progress,
                                    cancelled=cancelled, prepared_pool=prepared_pool)
        comparison = report["best_combo_comparison"]
        report["optimization"] = {
            "request": payload, "proposal_strategy": "distinct_trios_and_explicit_seeds",
            "initial_team_ids": [digest(team_json(parse_team(catalog, team)))
                                 for team in request.get("initial_teams", [])],
            "rounds_completed": 1,
            "stop_reason": ("declared_modelable_pool_exhausted"
                            if report["coverage"]["exhaustive_in_declared_modelable_pool"] else "candidate_budget"),
            "cell_visits_including_cache_reuse": report["battery_cells"],
            "planned_cell_visit_bound": comparison["planned_cells"],
            "unique_declared_cells": comparison["planned_cells"],
            "holdout_used_for_selection": False, "global_optimality_verified": False,
        }
        return report
    from .verified_meta import resolve_opponents
    request, verified_meta = resolve_opponents(catalog, request)
    obj(request, {"mode", "format_id", "cp_cap", "team", "anchors", "locked_slots",
                  "candidate_species", "max_candidates", "search_seed", "scenarios",
                  "own_policies", "opponent_policies", "seeds", "max_turns", "max_battles", "sampling", "prior_forms", "ruleset_id", "eligibility_mode", "charge_strategy_mode", "shield_tree", "workers", "opponent_policy_weights", "shield_error_rates", "opponent_moveset_pool", "opponent_source", "owner_cup_weights", "best_combo"},
        {"mode", "format_id", "scenarios"})
    ruleset = ruleset_preflight(request, catalog=catalog)
    preflight_own_forms(catalog, request)
    charge_mode = strategy_mode(request)
    mode = request["mode"]
    if type(mode) is not str or mode not in {"review", "search"}:
        raise ValueError("Optimization requires search or review mode")
    if mode == "search" and any(k in request for k in ("team", "locked_slots")):
        raise ValueError("Search cannot take a submitted team")
    if mode == "review" and ("team" not in request or "anchors" in request):
        raise ValueError("Review requires a team and uses locked_slots, not anchors")
    if mode == "review" and any(field in request for field in ("sampling", "prior_forms")):
        raise ValueError("sampling and prior_forms apply only to open/anchored search")
    rounds = count(payload.get("rounds", 3), 1, 10, "rounds")
    per_member = count(payload.get("finalist_movesets_per_member",
                                   1 if request.get('opponent_source') == 'weighted_evidence' and mode == 'search' else 0),
                       0, 10, "finalist_movesets_per_member")
    if per_member and mode != 'search':
        raise ValueError('Finalist equipment comparison requires optimize search mode')
    prune = payload.get('finalist_pruning', True)
    if type(prune) is not bool:
        raise ValueError('finalist_pruning must be boolean')
    beam = count(payload.get("beam_width", 3), 1, 20, "beam_width")
    limit = count(request.get("max_candidates", 12), 1, 200, "max_candidates")
    seed = count(request.get("search_seed", 0), 0, 2**31 - 1, "search_seed")
    budget = battle_budget(request)
    count(request.get("max_turns", 900), 1, 1800, "max_turns")
    # Validate common battery fields before source enumeration. The experiment
    # evaluator still performs its complete validation at execution.
    scenarios = parse_request_scenarios(catalog, request)
    require_released(catalog, [b.species_id for _, t, *_ in scenarios for b in t], ruleset["eligibility_mode"], context="Opponent scenarios")
    if mode == "review":
        require_released(catalog, [b.species_id for b in parse_team(catalog, request["team"])], ruleset["eligibility_mode"], context="Submitted team")
    own = own_policy_names(request)
    opposing = policy_names(request.get("opponent_policies", DEFAULT_OPPONENT_POLICIES))
    seeds = request.get("seeds", [0, 1])
    if (type(seeds) is not list or not 1 <= len(seeds) <= 20 or
            any(type(s) is not int for s in seeds) or len(set(seeds)) != len(seeds)):
        raise ValueError("seeds must be 1..20 distinct integers")
    for s in seeds:
        count(s, 0, 2**31 - 1, "chance seed")
    from .opponent_moveset_pool import expand_scenarios
    expanded, _ = expand_scenarios(catalog, scenarios, request.get("opponent_moveset_pool"),
                                   preselected=request.get('opponent_source') == 'weighted_evidence')
    unit = len(expanded) * len(own) * len(opposing) * len(seeds) * 2
    # Cumulative reevaluations hit the cell cache but still count against the
    # workload budget. Never silently shrink the requested scenario/policy set.
    targets = sorted({max(1, (limit * i + rounds - 1) // rounds) for i in range(1, rounds + 1)})
    deps = dependencies(catalog)
    cache = cache if cache is not None else MemoryCells()
    pool = ((prepared_pool if prepared_pool is not None else source_pool(catalog, request.get("candidate_species"), cancelled=cancelled, eligibility=ruleset["eligibility_mode"], ruleset=ruleset))
            if mode == "search" or "candidate_species" in request else ({}, []))
    pool = filter_pool(catalog, pool, ruleset["eligibility_mode"], ruleset)
    seeds_teams = []
    initial = {**request, "max_candidates": targets[0]}
    if mode == "search":
        # Check the complete candidate allowance before dividing it into rounds.
        # A tractable declared space needs one exhaustive evaluation, not repeated
        # stochastic proposals and cumulative reevaluations of partial samples.
        teams, initial_coverage = search_candidates(catalog, request, cancelled=cancelled, prepared_pool=pool)
        if "initial_teams" in payload:
            raw_seeds = payload["initial_teams"]
            if mode != "search" or type(raw_seeds) is not list or not 1 <= len(raw_seeds) <= min(20, limit):
                raise ValueError("initial_teams requires search mode and 1..min(20,max_candidates) exact teams")
            seeds_teams = [parse_team(catalog, raw) for raw in raw_seeds]
            if len(set(seeds_teams)) != len(seeds_teams):
                raise ValueError("initial_teams must be distinct")
            allowed = {row["species_id"] for row in pool[1] if row["modelable_loadouts"]} | {a["species_id"] for a in request.get("anchors", [])}
            ivs = {a["species_id"]: tuple(a["ivs"]) for a in request.get("anchors", []) if "ivs" in a}
            levels = {a["species_id"]: a["level"] for a in request.get("anchors", []) if "level" in a}
            cpms = load_reference_cpm()
            for team in seeds_teams:
                if (not satisfies(team, team, request.get("anchors", []), [], catalog) or
                        any(b.species_id not in allowed or
                            (b.ivs != ivs.get(b.species_id) or b.level != levels.get(b.species_id)) and
                            not (ruleset['league'] == 'master' and b.level == 51 and b.ivs == (15,15,15)
                                 and b.species_id not in ivs and b.species_id not in levels)
                            for b in team)):
                    raise ValueError("initial_teams must satisfy the declared pool, anchors and IV assumptions")
                try:
                    for build in team:
                        modeled_member(catalog, build, cpms, ruleset=ruleset)
                except (ValueError, SpecialMechanicRequired) as exc:
                    raise ValueError("initial_teams contains an unsupported reference loadout") from exc
            targets = sorted({max(len(seeds_teams), target) for target in targets})
        if initial_coverage["exhaustive_in_declared_modelable_pool"]:
            targets = [len(teams)]
        else:
            seed_set = set(seeds_teams)
            teams = (seeds_teams + [team for team in teams if team not in seed_set])[:targets[0]]
            initial_coverage["evaluated_candidate_teams"] = len(teams)
            initial_coverage["form_coverage"] = form_coverage(catalog, teams, pool[1], anchors=request.get("anchors", []),
                                                           previous_forms=request.get("prior_forms", []))
    else:
        if "initial_teams" in payload:
            raise ValueError("initial_teams applies only to search mode")
        teams, initial_coverage = review_candidates(catalog, initial, cancelled=cancelled,
                                                    replacement_groups=pool[0])
    mask_bound = mask_count_bound(charge_mode, ruleset)
    def team_masks(team):
        return charge_masks(team, charge_mode,
                            equipped=battle_charge_moves(catalog, team, ruleset=ruleset))
    planned = (sum(len(team_masks(t)) for t in teams) * unit
               if initial_coverage.get("exhaustive_in_declared_modelable_pool") else sum(targets) * unit * mask_bound)
    if per_member and not initial_coverage.get('exhaustive_in_declared_modelable_pool'):
        planned += targets[-1] * 3 * per_member * unit * mask_bound
    if planned > budget:
        raise ValueError(f"Optimization plans at most {planned} cell visits, exceeding max_battles={budget}")
    original = teams[0]
    anchors, locks = request.get("anchors", []), request.get("locked_slots", [])
    seen = set(teams)
    lineage = {digest(team_json(t)): {"round": 1, "kind": "seeded_finalist" if t in seeds_teams else "initial", "parent": None} for t in teams}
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
        kinds = Counter()
        if report is not None:
            parents = (select_parents(catalog, report["results"], beam) if strategy == "mixed" else
                       [parse_team(catalog, row["team"]) for row in report["results"][:beam]])
            local = (neighborhoods(catalog, parents, original, anchors, locks, rng,
                                  limit=limit * 4, cancelled=cancelled) if strategy == "mixed" else [])
            starting_count = len(teams)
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
                other_parents = []
                use_restart = (attempted % 2 == 0 if strategy == "random" else
                               (len(teams) - starting_count) % 2 == 1)
                if restarts and use_restart:
                    candidate, kind, parent_id = restarts.pop(), "restart", None
                elif strategy == "mixed" and local and attempted % 6 != 3:
                    candidate, kind, parent = local.popleft()
                    parent_id = digest(team_json(parent))
                elif strategy == "mixed" and len(parents) > 1 and attempted % 6 == 3:
                    candidate, chosen = recombine(catalog, parents, rng)
                    if candidate is None:
                        continue
                    kind, parent_id = "recombination", digest(team_json(chosen[0]))
                    other_parents = sorted({digest(team_json(p)) for p in chosen} - {parent_id})
                else:
                    candidate, kind = mutate(catalog, parent, pool[0], rng)
                    parent_id = digest(team_json(parent))
                if candidate in seen or not satisfies(candidate, original, anchors, locks, catalog):
                    continue
                seen.add(candidate)
                teams.append(candidate)
                kinds[kind] += 1
                lineage[digest(team_json(candidate))] = {"round": generation, "kind": kind, "parent": parent_id}
                if other_parents:
                    lineage[digest(team_json(candidate))]["other_parents"] = other_parents
            if len(teams) == len(report["results"]):
                stop = "no_new_candidate_within_proposal_budget"
                break
        # Evaluate every retained candidate under an identical complete battery.
        # Explicit alternatives prevent a second, hidden candidate generator.
        evaluation = {k: v for k, v in request.items() if k not in
                      {"anchors", "locked_slots", "candidate_species", "team", "max_candidates", "mode", "sampling", "prior_forms"}}
        evaluation.update(mode="review", team=team_json(original),
                          alternatives=[team_json(t) for t in teams[1:]], max_candidates=len(teams),
                          own_policies=own)
        offset = visits
        report = experiment_request(catalog, evaluation, cache=cache,
            cancelled=cancelled, progress=(lambda done, total: progress(offset + done, planned)) if progress else None)
        visits += report["battery_cells"]
        best = report["results"][0]
        history.append({"round": generation, "retained_candidates": len(teams), "proposal_attempts": attempted,
                        "accepted_proposal_kinds": dict(kinds),
                        "best_team_id": best["team_id"], "selected_policy": best["best_tested_policy"],
                        "robust_lower_bound": best["robust_tested_policy_lower_bound"],
                        "utility_bounds": best["battery_utility_bounds"]})
    if per_member:
        from .finalist_equipment import compare_equipment
        from .own_search_evidence import annotate_search_evidence

        def admissible(team):
            return satisfies(team, original, anchors, locks, catalog)

        pruning = []

        def evaluate_variants(variants, cutoffs):
            nonlocal visits
            evaluated = []
            for start in range(0, len(variants), 200):
                batch = variants[start:start+200]
                variant_request = {**evaluation, 'team': team_json(batch[0]),
                                   'alternatives': [team_json(team) for team in batch[1:]],
                                   'max_candidates': len(batch)}
                offset = visits
                scored = experiment_request(
                    catalog, variant_request, cache=cache, cancelled=cancelled,
                    screening=cutoffs if prune else None,
                    progress=(lambda done, total: progress(offset + done, planned)) if progress else None)
                visits += scored['battery_cells']
                evaluated.extend(scored['results'])
                if prune:
                    pruning.append(scored['pruning'])
                for team in batch:
                    team_id = digest(team_json(team))
                    lineage[team_id] = {'round': len(history) + 1, 'kind': 'finalist_equipment', 'parent': None}
                    seen.add(team)
            return evaluated

        leaders, comparison = compare_equipment(
            catalog, report['results'], pool[0], per_member=per_member, seed=seed,
            admissible=admissible, evaluate=evaluate_variants)
        report['results'] = leaders
        comparison['pruning'] = pruning
        report['finalist_moveset_comparison'] = comparison
        all_rows = leaders + comparison['other_tested_results']
        off_meta = annotate_search_evidence(catalog, all_rows, ruleset=ruleset, scenarios=expanded,
                                            weighted_audit=verified_meta if request.get('opponent_source') == 'weighted_evidence' else None)
        leader_ids = {row['team_id'] for row in leaders}
        off_meta['teams'] = [row for row in off_meta['teams'] if row['team_id'] in leader_ids]
        report['off_meta_viable_teams'] = off_meta
        report['battery_cells'] = (sum(row['total_cells'] for row in all_rows) +
                                   sum(team['full_accuracy_cells'] for batch in pruning for team in batch['dropped']))
    else:
        all_rows = report['results']
    if dependencies(catalog) != deps:
        raise ValueError("Dependencies changed during optimization")
    if mode == "search":
        report["original_team_id"] = None
        for row in all_rows:
            row.pop("paired_delta_bounds_vs_original_same_policy", None)
    for row in all_rows:
        row["search_lineage"] = lineage[row["team_id"]]
        row["edit"] = {"kind": "original" if mode == "review" and row["team_id"] == report["original_team_id"]
                       else "adaptive_search_hypothesis"}
    report["coverage"] = {"method": "bounded_multiround_full_team_search", "evaluated_candidate_teams": len(all_rows),
        "exhaustive_in_declared_modelable_pool": initial_coverage.get("exhaustive_in_declared_modelable_pool", False),
        "initial_coverage": initial_coverage, "all_IVs_searched": False,
        "replacement_pool_census": pool[1] if mode == "review" else []}
    if mode == "search":
        report["coverage"]["form_coverage"] = form_coverage(catalog, teams, pool[1], anchors=anchors,
                                                         previous_forms=request.get("prior_forms", []))
    report["optimization"] = {"request": deepcopy(payload), "history": history, "lineage": lineage,
        "proposal_strategy": strategy, "proposal_attempt_bound_per_round": limit * 100,
        "initial_team_ids": [digest(team_json(team)) for team in seeds_teams],
        "score_based_species_or_combination_exclusions": False,
        "all_evaluated_candidates_retained": (len(all_rows) == len(seen) or per_member and
            len(all_rows) + sum(len(batch['dropped']) for batch in pruning) == len(seen)),
        "neighborhood_bound_per_parent_per_round": limit * 4 if strategy == "mixed" else None,
        "rounds_completed": len(history), "stop_reason": stop, "cell_visits_including_cache_reuse": visits,
        "planned_cell_visit_bound": planned, "unique_declared_cells": sum(len(team_masks(t)) for t in seen) * unit,
        "charge_strategy_mode": charge_mode, "mask_bound_per_team_for_unexhausted_rounds": mask_bound,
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

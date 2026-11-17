"""Frozen-policy out-of-battery research evaluation with leakage declarations.

Selecting a policy on test opponents would leak test outcomes. This evaluator
freezes the discovery policy for each team and performs no test-set selection.
Synthetic hypotheses cannot become authenticated real-world validation here.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
from datetime import date
import json
from pathlib import Path

from .catalog import Catalog
from .experiment_cache import ExperimentCache, dependencies, digest
from .experiments import own_policy_names, DEFAULT_OPPONENT_POLICIES, parse_shield_tree, shield_errors, count, experiment_request, obj, parse_scenarios, parse_team, policy_names, team_json, text_id
from .rulesets import ruleset_preflight
from .strategy_space import battle_charge_moves, mask_json, phase_json, validate_allowlists, validate_phases


def freeze_discovery(catalog, discovery):
    discovery = deepcopy(discovery)
    if (type(discovery) is not dict or discovery.get("status") != "experimental_full_team_comparison" or
            discovery.get("dependencies") != dependencies(catalog)):
        raise ValueError("Discovery report is missing or belongs to stale source/engine dependencies")
    request = discovery.get("request")
    if type(request) is not dict or discovery.get("run_id") != digest({"request": request, "dependencies": discovery["dependencies"]}):
        raise ValueError("Discovery request fingerprint does not match")
    ruleset = ruleset_preflight(request, catalog=catalog)
    if type(discovery.get("results")) is not list or not discovery["results"]:
        raise ValueError("Discovery contains no candidate results")
    frozen = []
    seen = set()
    for row in discovery["results"]:
        team = parse_team(catalog, row["team"])
        identity = digest([b.json() for b in team])
        if identity != row["team_id"] or identity in seen:
            raise ValueError("Duplicate or inconsistent frozen team identity")
        if row["best_tested_policy"] not in own_policy_names(request):
            raise ValueError("Frozen policy was not in the discovery battery")
        seen.add(identity)
        saved = {"team_id": identity, "team": row["team"], "policy": row["best_tested_policy"]}
        if "best_tested_charge_phases" in row and "best_tested_charge_allowlists" in row:
            raise ValueError("Frozen move-use strategy cannot carry both a static allowlist and shield phases")
        if "best_tested_charge_phases" in row:
            phases = validate_phases(team, row["best_tested_charge_phases"],
                                     equipped=battle_charge_moves(catalog, team, ruleset=ruleset))
            listed = phase_json(phases)
            sid = digest({"policy": row["best_tested_policy"], "charge_phases": listed})
            if (row.get("best_tested_strategy_id") != sid or not any(
                    s.get("strategy_id") == sid and s.get("policy") == row["best_tested_policy"] and
                    s.get("charge_phases") == listed for s in row.get("strategy_results", []))):
                raise ValueError("Frozen shield-phase strategy was not in the declared discovery results")
            saved["charge_phases"] = listed
        elif "best_tested_charge_allowlists" in row:
            allowed = validate_allowlists(team, row["best_tested_charge_allowlists"],
                equipped=battle_charge_moves(catalog, team, ruleset=ruleset))
            sid = digest({"policy": row["best_tested_policy"], "charge_allowlists": mask_json(allowed)})
            if (row.get("best_tested_strategy_id") != sid or not any(
                    s.get("strategy_id") == sid and s.get("policy") == row["best_tested_policy"] and
                    s.get("charge_allowlists") == mask_json(allowed) for s in row.get("strategy_results", []))):
                raise ValueError("Frozen move-use strategy was not in the declared discovery results")
            saved["charge_allowlists"] = mask_json(allowed)
        frozen.append(saved)
    return {"discovery_run_id": discovery["run_id"], "dependencies": discovery["dependencies"],
            "teams": frozen, "original_team_id": discovery.get("original_team_id"),
            "shield_tree": {k: discovery['shield_tree'][k] for k in ('max_depth', 'thrower_model', 'epsilon', 'charge_lookahead_turns')},
            "shield_error_rates": discovery['shield_error_rates'],
            "opponent_policy_weights": discovery['opponent_policy_weights'],
            "opponent_moveset_pool": {k: discovery['opponent_moveset_pool'][k]
                                      for k in ('enabled', 'meta_weight', 'niche_cutoff', 'max_per_member')},
            "training_scenarios": request["scenarios"], "format_id": request["format_id"],
            "ruleset_id": ruleset["ruleset_id"], 'cp_cap': ruleset['cp_cap'], "eligibility_mode": ruleset["eligibility_mode"],
            "caller_supplied_report_not_independently_authenticated": True}


def _evidence_split(training, test):
    # Human-declared dates/identity links are useful integrity checks, not
    # authentication. Separate existing footage audit tools provide deeper
    # recording/creator/derivative graph checks.
    seen, days = [], []
    missing = []
    for label, scenarios in (("discovery", training), ("holdout", test)):
        identity, dates = set(), []
        for row in scenarios:
            evidence = row.get("evidence")
            if evidence is None:
                missing.append(label + ":" + row["id"])
                continue
            obj(evidence, {"date", "battle_id", "recording_id", "creator_id", "duplicate_group_ids"},
                {"date", "battle_id", "recording_id", "creator_id"})
            dates.append(date.fromisoformat(text_id(evidence["date"])))
            for key in ("battle_id", "recording_id", "creator_id"):
                identity.add((key, text_id(evidence[key])))
            duplicates = evidence.get("duplicate_group_ids", [])
            if type(duplicates) is not list or any(type(x) is not str or not x for x in duplicates):
                raise ValueError("Duplicate groups must be an array of identity strings")
            identity.update(("duplicate_group", x) for x in duplicates)
        seen.append(identity)
        days.append(dates)
    overlap = seen[0] & seen[1]
    if overlap:
        raise ValueError("Declared discovery/holdout recording, battle, creator or duplicate-group overlap")
    if days[0] and days[1] and max(days[0]) >= min(days[1]):
        raise ValueError("Holdout evidence must be strictly later than all discovery evidence")
    return {"declarations_complete": not missing, "missing_evidence_cases": missing,
            "declared_identity_overlap": False, "dates_strictly_later": bool(days[0] and days[1]),
            "source_authentication_verified": False, "undeclared_copies_detectable": False}


def evaluate_frozen(catalog, discovery, request, *, cache=None, progress=None, cancelled=None):
    catalog = Catalog.snapshot(catalog)
    discovery, request = deepcopy(discovery), deepcopy(request)
    obj(request, {"format_id", "scenarios", "opponent_policies", "seeds", "max_turns", "max_battles", "ruleset_id", "cp_cap", "eligibility_mode", "workers", "shield_tree", "shield_error_rates", "opponent_policy_weights", "opponent_moveset_pool"},
        {"format_id", "scenarios"})
    original_request = deepcopy(request)
    frozen = freeze_discovery(catalog, discovery)
    for field in ("ruleset_id", "cp_cap", "eligibility_mode"):
        if field in request and request[field] != frozen[field]:
            raise ValueError("Holdout ruleset and eligibility must match discovery")
        request[field] = frozen[field]
    if request["format_id"] != frozen["format_id"]:
        raise ValueError("Holdout format must match discovery format")
    if 'shield_tree' in request and parse_shield_tree(request['shield_tree']) != parse_shield_tree(frozen['shield_tree']):
        raise ValueError('Holdout must freeze the discovery shield_tree configuration')
    request['shield_tree'] = frozen['shield_tree']
    request.setdefault('shield_error_rates', frozen['shield_error_rates'])
    if shield_errors(request['shield_error_rates'])['own'] != frozen['shield_error_rates']['own']:
        raise ValueError('Holdout must freeze the own shield error rate')
    request.setdefault('opponent_moveset_pool', frozen['opponent_moveset_pool'])
    from .experiments import parse_request_scenarios
    training = parse_request_scenarios(catalog, discovery['request'])
    testing = parse_scenarios(catalog, request["scenarios"])
    train_ids = {s["id"] for s in frozen["training_scenarios"]}
    if train_ids & {s["id"] for s in request["scenarios"]}:
        raise ValueError("Holdout scenario IDs overlap discovery")
    training_teams = {digest(team_json(team)) for _, team, *_ in training}
    if training_teams & {digest(team_json(team)) for _, team, *_ in testing}:
        raise ValueError("Holdout repeats an exact discovery opponent team; renaming a scenario is not a new case")
    split = _evidence_split(frozen["training_scenarios"], request["scenarios"])
    policies = policy_names(request.get("opponent_policies", DEFAULT_OPPONENT_POLICIES))
    seeds = request.get("seeds", [0, 1])
    if type(seeds) is not list or not 1 <= len(seeds) <= 20 or any(type(s) is not int for s in seeds) or len(set(seeds)) != len(seeds):
        raise ValueError("Holdout seeds must be an array of 1..20 distinct integers")
    for seed in seeds:
        count(seed, 0, 2**31 - 1, "chance seed")
    from .opponent_moveset_pool import expand_scenarios
    expanded, _ = expand_scenarios(catalog, testing, request.get('opponent_moveset_pool'))
    planned = len(frozen["teams"]) * len(expanded) * len(policies) * len(seeds) * 2
    budget = count(request.get("max_battles", 5000), 1, 100000, "max_battles")
    if planned > budget:
        raise ValueError(f"Complete frozen battery requires {planned} cells, exceeding max_battles={budget}")
    results = []
    # Each frozen team carries its own previously selected policy. Testing a
    # battery and picking another policy here is deliberately impossible.
    for index, row in enumerate(frozen["teams"]):
        if cancelled is not None and cancelled():
            raise InterruptedError("Holdout cancelled")
        result = experiment_request(catalog, {**request, "mode": "review", "team": row["team"],
                                    "alternatives": [], "max_candidates": 1, "own_policies": [row["policy"]],
                                    **({"charge_allowlists": row["charge_allowlists"]} if "charge_allowlists" in row else {}),
                                    **({"charge_phases": row["charge_phases"]} if "charge_phases" in row else {})},
                                    cache=cache, cancelled=cancelled,
                                    progress=(lambda done, total, index=index:
                                              progress(index * total + done, planned)) if progress else None)
        results.append(result["results"][0])
    return {"status": "frozen_policy_out_of_battery_evaluation", "frozen_discovery": frozen,
            "holdout_request": original_request, "effective_holdout_request": request, "declared_evidence_split": split,
            "results_in_frozen_discovery_order_not_test_ranked": results,
            "policy_reselected_on_holdout": False, "real_game_parity_verified": False,
            "eligible_for_strategic_ranking": False,
            "note": "New-scenario sensitivity only unless independent permissioned game/human evidence is authenticated. "
                    "Caller-declared identity/date checks cannot prove real-world prediction calibration."}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Evaluate frozen discovery teams/policies on new scenarios")
    parser.add_argument("--discovery", required=True)
    parser.add_argument("--request", required=True)
    parser.add_argument("--db", default=str(Path.home() / ".cache/countercurrent/experiments.sqlite3"))
    args = parser.parse_args(argv)
    with ExperimentCache(args.db) as cache:
        result = evaluate_frozen(Catalog.pinned(), json.loads(Path(args.discovery).read_text()),
                                 json.loads(Path(args.request).read_text()), cache=cache)
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

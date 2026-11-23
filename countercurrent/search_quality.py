"""Matched-battery search checks against exhaustive tractable reference pools."""
from copy import deepcopy
import json
import sqlite3
from pathlib import Path
from time import perf_counter

from .adaptive_search import MemoryCells, optimize_request
from .catalog import Catalog
from .engine_contract import normalize_request
from .search_proposals import proposal_strategy
from .rulesets import ruleset_preflight
from .strategy_space import battle_charge_moves, charge_masks, mask_count_bound, strategy_mode
from .experiments import (DEFAULT_OWN_POLICIES, check_cancelled, count, experiment_request, obj, parse_scenarios,
                          policy_names, search_candidates, source_pool)


def objective(row):
    return (row["robust_tested_policy_lower_bound"], row["battery_utility_bounds"][0])


def compare_reference(reference, trial):
    """Measure the actual lower-bound objective; unresolved cells remain unknown."""
    if not reference["coverage"].get("exhaustive_in_declared_modelable_pool"):
        raise ValueError("Reference must exhaust its declared modelable pool")
    if reference["dependencies"] != trial["dependencies"] or any(
            reference["request"].get(field) != trial["request"].get(field)
            for field in ("format_id", "cp_cap", "ruleset_id", "eligibility_mode", "charge_strategy_mode", "scenarios", "own_policies", "opponent_policies", "seeds", "max_turns")):
        raise ValueError("Reference and search must use identical dependencies and battle assumptions")
    reference_ids = {row["team_id"] for row in reference["results"]}
    trial_ids = {row["team_id"] for row in trial["results"]}
    if not trial_ids <= reference_ids:
        raise ValueError("Search generated teams outside the exhaustive reference pool")
    best = objective(reference["results"][0])
    found = objective(trial["results"][0])
    optimal_ids = {row["team_id"] for row in reference["results"] if objective(row) == best}
    return {"evaluated_team_fraction": len(trial_ids) / len(reference_ids),
            "best_lower_bound_objective_recovered": found == best,
            "optimal_objective_team_recall": len(trial_ids & optimal_ids) / len(optimal_ids),
            "reference_best_objective": list(best), "search_best_objective": list(found),
            "robust_lower_bound_regret": best[0] - found[0],
            "aggregate_lower_bound_regret_when_robust_equal": best[1] - found[1] if best[0] == found[0] else None,
            "all_reference_cells_resolved": all(r["resolved_cells"] == r["total_cells"] for r in reference["results"]),
            "all_search_cells_resolved": all(r["resolved_cells"] == r["total_cells"] for r in trial["results"])}


def _controls(values, name, low, high, maximum=10):
    if type(values) is not list or not 1 <= len(values) <= maximum:
        raise ValueError(name + f" must contain 1..{maximum} distinct integers")
    for value in values:
        count(value, low, high, name)
    if len(set(values)) != len(values):
        raise ValueError(name + " must contain distinct integers")
    return list(values)


def benchmark_request(catalog, request, *, candidate_budgets=None, search_seeds=None,
                      max_cell_visits=100000, cache=None, cancelled=None):
    """Compare bounded optimizer trials with the entire SAME declared small pool."""
    catalog = Catalog.snapshot(catalog)
    request = deepcopy(request)
    kind, native, _ = normalize_request(request)
    if kind == "guided":
        raise ValueError("Search-quality benchmarks require an explicit opponent battery")
    if kind == "optimize":
        obj(native, {"experiment", "rounds", "beam_width", "proposal_strategy", "initial_teams"}, {"experiment"})
    if "initial_teams" in native:
        raise ValueError("Benchmark initial discovery without initial_teams; measure seeded refinement separately")
    strategy = proposal_strategy(native.get("proposal_strategy", "random"))
    experiment = deepcopy(native.get("experiment", native))
    if type(experiment) is not dict or experiment.get("mode") != "search":
        raise ValueError("Search-quality benchmarks require open/core search mode")
    if "scenarios" not in experiment or "format_id" not in experiment:
        raise ValueError("Search-quality benchmarks require an explicit format and opponent battery")
    ruleset = ruleset_preflight(experiment, catalog=catalog)
    charge_mode = strategy_mode(experiment)
    budgets = _controls([4, 12, 24] if candidate_budgets is None else candidate_budgets, "candidate_budgets", 1, 200)
    seeds = _controls([0, 1, 2] if search_seeds is None else search_seeds, "search_seeds", 0, 2**31 - 1)
    if len(budgets) * len(seeds) > 30:
        raise ValueError("At most 30 matched search trials are supported")
    cap = count(max_cell_visits, 1, 100000, "max_cell_visits")
    rounds = count(native.get("rounds", 3), 1, 10, "rounds")
    beam = count(native.get("beam_width", 3), 1, 20, "beam_width")
    check_cancelled(cancelled)
    pool = source_pool(catalog, experiment.get("candidate_species"), cancelled=cancelled, eligibility=ruleset["eligibility_mode"], ruleset=ruleset)
    exhaustive = {**experiment, "max_candidates": 200}
    teams, coverage = search_candidates(catalog, exhaustive, prepared_pool=pool, cancelled=cancelled)
    if not coverage["exhaustive_in_declared_modelable_pool"]:
        raise ValueError("Declared modelable team space exceeds 200; choose an explicit tractable pool/core for benchmarking")
    scenarios = parse_scenarios(catalog, experiment["scenarios"])
    own = policy_names(experiment.get("own_policies", list(DEFAULT_OWN_POLICIES)), own=True)
    opposing = policy_names(experiment.get("opponent_policies", ["protect_cheap", "preserve_expensive"]))
    chance = _controls(experiment.get("seeds", [0, 1]), "chance seeds", 0, 2**31 - 1, maximum=20)
    unit = len(scenarios) * len(own) * len(opposing) * len(chance) * 2
    per_run_cap = count(experiment.get("max_battles", 5000), 1, 100000, "max_battles")
    reference_cells = sum(len(charge_masks(t, charge_mode,
        equipped=battle_charge_moves(catalog, t, ruleset=ruleset))) for t in teams) * unit
    bounds = {budget: (reference_cells if budget >= len(teams) else sum(
        sorted({max(1, (budget * i + rounds - 1) // rounds) for i in range(1, rounds + 1)})) * unit *
        mask_count_bound(charge_mode, ruleset)) for budget in budgets}
    planned = reference_cells + sum(bounds.values()) * len(seeds)
    if max([reference_cells, *bounds.values()]) > per_run_cap or planned > cap:
        raise ValueError(f"Benchmark plans at most {planned} cell visits; exceeds per-run max_battles or max_cell_visits={cap}")
    cache = cache if cache is not None else MemoryCells()
    start = perf_counter()
    reference = experiment_request(catalog, exhaustive, cache=cache, cancelled=cancelled, prepared_pool=pool)
    reference_seconds = perf_counter() - start
    trials = []
    for budget in budgets:
        for seed in seeds:
            check_cancelled(cancelled)
            payload = {"experiment": {**experiment, "max_candidates": budget, "search_seed": seed},
                       "rounds": rounds, "beam_width": beam, "proposal_strategy": strategy}
            start = perf_counter()
            report = optimize_request(catalog, payload, cache=cache, cancelled=cancelled, prepared_pool=pool)
            trials.append({"candidate_budget": budget, "search_seed": seed, "request": payload,
                           "elapsed_seconds": perf_counter() - start,
                           "metrics": compare_reference(reference, report), "report": report})
    visits = reference["battery_cells"] + sum(t["report"]["optimization"]["cell_visits_including_cache_reuse"] for t in trials)
    return {"status": "exhaustive_declared_pool_search_quality_benchmark", "schema_version": 1,
            "dependencies": reference["dependencies"], "source_request": deepcopy(request),
            "reference_team_count": len(reference["results"]), "reference_elapsed_seconds": reference_seconds,
            "reference_report": reference, "trials": trials, "cell_visits": visits,
            "proposal_strategy": strategy,
            "planned_cell_visit_bound": planned, "max_cell_visits": cap,
            "cache_shared_across_reference_and_trials": True, "holdout_used_for_selection": False,
            "eligible_for_strategic_ranking": False,
            "limits": ["Exhaustive only within declared source loadouts, exact anchors/order constraints and reference IV assumptions.",
                       "Metrics compare the same discovery-battery lower-bound objective; unresolved outcomes do not prove a true optimum.",
                       "Shared-cache timings measure orchestration and reuse, not independent uncached optimizer speed.",
                       "Search controls are development data. This benchmark does not validate live mechanics, meta coverage or human behavior."]}


def summarize(report):
    lines = ["# Countercurrent search-quality benchmark", "",
             f"Proposal strategy: {report['proposal_strategy']}",
             f"Exhaustive reference: {report['reference_team_count']} declared ordered loadouts.",
             f"Cell visits: {report['cell_visits']} / {report['max_cell_visits']} (including reuse).", "",
             "| Budget | Seed | Teams covered | Best objective recovered | Robust regret | Aggregate regret when robustness ties | Reference resolved |",
             "| --- | --- | --- | --- | --- | --- | --- |"]
    for trial in report["trials"]:
        m = trial["metrics"]
        aggregate = m["aggregate_lower_bound_regret_when_robust_equal"]
        aggregate_text = "n/a" if aggregate is None else f"{aggregate:.6g}"
        lines.append(f"| {trial['candidate_budget']} | {trial['search_seed']} | {m['evaluated_team_fraction']:.1%} | {m['best_lower_bound_objective_recovered']} | {m['robust_lower_bound_regret']:.6g} | {aggregate_text} | {m['all_reference_cells_resolved']} |")
    return "\n".join([*lines, "", *report["limits"], ""])


def main(argv=None):
    import argparse
    import sys
    from .catalog import Catalog
    from .experiment_cache import ExperimentCache
    from .run_search import _save
    from .today_log import _private_path
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--candidate-budgets", type=int, nargs="+", default=[4, 12, 24])
    parser.add_argument("--search-seeds", type=int, nargs="+", default=[0, 1, 2])
    parser.add_argument("--max-cell-visits", type=int, default=100000)
    parser.add_argument("--db", default=str(Path.home() / ".cache/countercurrent/experiments.sqlite3"))
    args = parser.parse_args(argv)
    try:
        request = json.loads(Path(args.request).read_text())
        output = _private_path(Path(args.output_dir) / "request.json").parent
        output.mkdir(mode=0o700, parents=True, exist_ok=False)
        render = lambda value: json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n"
        _save(output, "request.json", render(request))
        controls = {"candidate_budgets": args.candidate_budgets, "search_seeds": args.search_seeds,
                    "max_cell_visits": args.max_cell_visits}
        _save(output, "controls.json", render(controls))
        _save(output, "manifest.json", render({"schema_version": 1, "state": "prepared"}))
        with ExperimentCache(args.db) as cache:
            report = benchmark_request(Catalog.pinned(), request, cache=cache, **controls)
        _save(output, "report.json", render(report))
        _save(output, "summary.md", summarize(report))
        _save(output, "manifest.json", render({"schema_version": 1, "state": "complete", "dependencies": report["dependencies"],
                                              "request_file": "request.json", "controls_file": "controls.json",
                                              "report_file": "report.json", "summary_file": "summary.md"}))
        print(summarize(report))
        return 0
    except sqlite3.Error as exc:
        print("Cache storage error: " + str(exc) + ". Saved inputs remain available; use a fresh --db and new output directory.", file=sys.stderr)
        return 1
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

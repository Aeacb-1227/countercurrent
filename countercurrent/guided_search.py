"""Generate an explicit synthetic opponent battery for a guided team search.

The source-wide sample is independent of the submitted team, ownership and
search feedback. It is a sensitivity baseline, never an estimated live meta.
"""
from copy import deepcopy
from .catalog import Catalog

from .adaptive_search import optimize_request
from .experiment_cache import dependencies
from .search_proposals import proposal_strategy
from .experiments import (check_cancelled, count, experiment_request, obj,
                          report_progress, search_candidates, source_pool, team_json)
from .rulesets import preflight_own_forms, ruleset_preflight


def guided_request(catalog, payload, *, cache=None, progress=None, cancelled=None):
    catalog = Catalog.snapshot(catalog)
    payload = deepcopy(payload)
    obj(payload, {"experiment", "scenario_count", "scenario_seed", "rounds", "beam_width", "proposal_strategy", "initial_teams"}, {"experiment"})
    strategy = proposal_strategy(payload.get("proposal_strategy", "random"))
    request = deepcopy(payload["experiment"])
    if type(request) is not dict or "scenarios" in request:
        raise ValueError("Guided search supplies its own declared synthetic scenarios")
    ruleset_preflight(request, catalog=catalog)
    preflight_own_forms(catalog, request)
    rounds = count(payload.get("rounds", 3), 1, 10, "rounds")
    beam = count(payload.get("beam_width", 3), 1, 20, "beam_width")
    deps = dependencies(catalog)
    report_progress(progress, 0, None, "opponents")
    scenarios, pool, generation = sample_opponents(catalog, payload, cancelled=cancelled, progress=progress, cache=cache)
    report_progress(progress, 0, None, "candidates")
    request["scenarios"] = scenarios
    # Reuse only an identical all-source pool. User-declared candidate pools
    # must never constrain the independent opponent battery.
    reusable = pool if "candidate_species" not in request else None
    if rounds == 1 and "initial_teams" not in payload:
        report = experiment_request(catalog, request, cache=cache, progress=progress,
                                    cancelled=cancelled, prepared_pool=reusable)
    else:
        report = optimize_request(catalog, {"experiment": request, "rounds": rounds,
            "beam_width": beam, "proposal_strategy": strategy,
            **({"initial_teams": payload["initial_teams"]} if "initial_teams" in payload else {})}, cache=cache, progress=progress,
            cancelled=cancelled, prepared_pool=reusable)
    if dependencies(catalog) != deps:
        raise ValueError("Dependencies changed while preparing the guided experiment")
    report["opponent_generation"] = {**generation, "request": deepcopy(payload)}
    report["limits"].append("Automatically generated opponents are synthetic source samples, not the live meta or evidence of human team choices.")
    return report


def sample_opponents(catalog, settings, *, cancelled=None, progress=None, cache=None):
    count_requested = count(settings.get("scenario_count", 4), 1, 30, "scenario_count")
    seed = count(settings.get("scenario_seed", 1701), 0, 2**31 - 1, "scenario_seed")
    check_cancelled(cancelled)
    scope = settings.get("experiment", settings)
    ruleset = ruleset_preflight(scope, catalog=catalog)
    pool = source_pool(catalog, cancelled=cancelled, eligibility=ruleset["eligibility_mode"], ruleset=ruleset, progress=progress, cache=cache)
    opponents, coverage = search_candidates(catalog, {"max_candidates": count_requested,
        "search_seed": seed, "format_id": scope['format_id'], 'ruleset_id': ruleset['ruleset_id'],
        'cp_cap': ruleset['cp_cap'], "eligibility_mode": ruleset["eligibility_mode"]}, prepared_pool=pool, cancelled=cancelled, progress=progress, cache=cache)
    scenarios = [{"id": f"source-sample-{seed}-{i + 1}", "basis": "hypothesis",
        "team": team_json(team), "weight": 1} for i, team in enumerate(opponents)]
    if cache is not None and hasattr(cache, "put_prepared"):
        from .experiment_cache import dependencies, digest
        cache.put_prepared(digest({"kind": "opponents", "dependencies": dependencies(catalog),
                                   "count": count_requested, "seed": seed, "ruleset_id": ruleset["ruleset_id"],
                                   "eligibility": ruleset["eligibility_mode"]}),
                           {"scenarios": scenarios})
    return scenarios, pool, {"method": "independent_source_species_balanced_sample",
        "seed": seed, "requested_teams": count_requested, "generated_teams": len(opponents),
        "coverage": coverage, "conditioned_on_own_team": False, "observed_human_data": False,
        "population_representative": False}


def guided_evaluation(catalog, discovery, request, *, cache=None, progress=None, cancelled=None):
    from .validation import evaluate_frozen
    obj(request, {"format_id", "scenario_count", "scenario_seed", "seeds", "opponent_policies", "ruleset_id", "cp_cap",
                  "eligibility_mode", "elapsed_clock_model"},
        {"format_id", "scenario_seed"})
    deps = dependencies(catalog)
    from .validation import freeze_discovery
    frozen = freeze_discovery(catalog, discovery)
    request = deepcopy(request)
    for field in ("ruleset_id", "cp_cap", "eligibility_mode"):
        if field in request and request[field] != frozen[field]:
            raise ValueError("Holdout ruleset and eligibility must match discovery")
        request[field] = frozen[field]
    scenarios, _, generation = sample_opponents(catalog, request, cancelled=cancelled, cache=cache)
    evaluation = {k: v for k, v in request.items() if k not in {"scenario_count", "scenario_seed"}}
    evaluation["scenarios"] = scenarios
    # Existing holdout validation rejects discovery-overlapping opponents,
    # including exact teams renamed under a different seed. No resampling
    # based on test outcomes, policy reselection or test-score reranking.
    result = evaluate_frozen(catalog, discovery, evaluation, cache=cache,
                            progress=progress, cancelled=cancelled)
    if dependencies(catalog) != deps:
        raise ValueError("Dependencies changed while preparing guided evaluation")
    result["opponent_generation"] = generation
    result["generated_evaluation_request"] = evaluation
    return result

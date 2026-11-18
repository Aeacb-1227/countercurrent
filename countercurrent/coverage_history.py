"""Continue discovery under the same declared battery without losing prior finalists."""
from copy import deepcopy
from .catalog import Catalog
from .best_combo import rank_key

from .engine_contract import normalize_request
from .experiment_cache import digest
from .experiments import count, experiment_request
from .validation import freeze_discovery


def _source_request(report):
    if report.get("discovery_history"):
        return report["discovery_history"]["source_request"]
    if report.get("opponent_generation"):
        return report["opponent_generation"]["request"]
    if report.get("optimization"):
        return report["optimization"]["request"]
    return report["request"]


def _scope(request):
    kind, native, _ = normalize_request(request)
    native = deepcopy(native)
    experiment = native.get("experiment", native)
    if type(experiment) is not dict or experiment.get("mode") != "search":
        raise ValueError("Coverage continuation requires open/core discovery")
    for key in ("search_seed", "max_candidates", "max_battles", "sampling", "prior_forms", "initial_teams"):
        experiment.pop(key, None)
    if "experiment" in native:
        native.pop("rounds", None)
        native.pop("beam_width", None)
        native.pop("proposal_strategy", None)
        native.pop("initial_teams", None)
    return {"kind": kind, "request": native}


def continuation_request(catalog, request, previous):
    # Existing validation checks dependencies, request fingerprint, team IDs,
    # source builds and selected policies. It does not authenticate caller files.
    freeze_discovery(catalog, previous)
    source = _source_request(previous)
    if _scope(request) != _scope(source):
        raise ValueError("Continuation requires the same declared format, pool, anchors, scenarios, policies and chance seeds")
    _, prior_native, _ = normalize_request(source)
    prior_experiment = prior_native.get("experiment", prior_native)
    forms = set(prior_experiment.get("prior_forms", []))
    forms.update(member["species_id"] for row in previous["results"] for member in row["team"])
    if "best_combo_comparison" in previous:
        forms.update(previous["coverage"]["form_coverage"]["cumulative_represented_form_ids"])
    # A cumulative finalist report retains coverage from all completed batches,
    # including teams dropped from the shortlist after actual evaluation.
    if previous.get("discovery_history"):
        forms.update(previous["discovery_history"]["evaluated_form_ids"])
    if any(sid not in catalog.species for sid in forms):
        raise ValueError("Continuation contains unknown historical source forms")
    effective = deepcopy(request)
    _, native, _ = normalize_request(effective)
    experiment = native.get("experiment", native)
    experiment.update(sampling="balanced", prior_forms=sorted(forms))
    return effective


def refinement_request(catalog, request, previous):
    """Retain leading saved teams as explicit seeds for a matched mixed search."""
    freeze_discovery(catalog, previous)
    if _scope(request) != _scope(_source_request(previous)):
        raise ValueError("Refinement requires the same declared discovery scope and battery")
    effective = deepcopy(request)
    kind, native, version = normalize_request(effective)
    if kind == "experiment":
        native = {"experiment": native, "rounds": 3, "beam_width": 3}
        effective = {"schema_version": version, "kind": "optimize", "request": native} if version else native
    experiment = native["experiment"]
    limit = count(experiment.get("max_candidates", 12), 1, 200, "max_candidates")
    rounds = count(native.get("rounds", 3), 1, 10, "rounds")
    beam = count(native.get("beam_width", 3), 1, 20, "beam_width")
    width = min(beam, max(1, (limit + rounds - 1) // rounds), len(previous["results"]))
    selected = previous["results"][:width]
    native.update(proposal_strategy="mixed", initial_teams=[deepcopy(row["team"]) for row in selected])
    return effective, {"parent_run_id": previous["run_id"], "seed_team_ids": [row["team_id"] for row in selected],
                       "parent_best_lower_bound_objective": list(previous["results"][0]["battery_utility_bounds"]),
                       "scope_sha256": digest(_scope(request)), "holdout_used_for_selection": False,
                       "note": "Leading parent teams remain evaluated under the identical complete discovery battery; mixed proposals explore their moves, order and combinations. This is not full partner/strategy exhaustion."}


def combine_discovery(catalog, current, previous, source_request, *, cache=None):
    catalog = Catalog.snapshot(catalog)
    current, previous, source_request = deepcopy(current), deepcopy(previous), deepcopy(source_request)
    """Reevaluate cumulative finalists under the identical complete discovery battery."""
    freeze_discovery(catalog, previous)
    freeze_discovery(catalog, current)
    if _scope(source_request) != _scope(_source_request(previous)):
        raise ValueError("Historical discovery scope changed")
    if _scope(source_request) != _scope(_source_request(current)):
        raise ValueError("Current discovery scope changed")
    joint = "best_combo_comparison" in current
    identity = "trio_id" if joint else "team_id"
    distinct = {}
    for row in sorted((*previous["results"], *current["results"]), key=rank_key):
        distinct.setdefault(row[identity], row)
    chosen = list(distinct.values())[:200]
    request = deepcopy(current["request"])
    for key in ("anchors", "candidate_species", "candidate_builds", "locked_slots", "sampling", "prior_forms",
                "best_combo", "leaderboard_size", "initial_teams", "best_combo_pruning"):
        request.pop(key, None)
    request.update(mode="review", team=chosen[0]["team"], alternatives=[row["team"] for row in chosen[1:]],
                   max_candidates=len(chosen))
    visits = current.get("optimization", {}).get("cell_visits_including_cache_reuse", current["battery_cells"])
    extra = sum(row["total_cells"] for row in chosen)
    budget = request.get("max_battles", None if joint else 5000)
    if budget is not None and visits + extra > budget:
        raise ValueError(f"Continuation and finalist reevaluation require {visits + extra} cell visits, exceeding max_battles={budget}; completed batch is saved")
    if joint:
        # Each selected configuration already represents the winner of its
        # trio. Regrade the frozen equipment on the matched battery, using
        # bounded batches so historical leaders need no old cell ceiling.
        reevaluated = []
        for candidate in chosen:
            regrade = experiment_request(catalog, {**request, "team": candidate["team"],
                "alternatives": [], "max_candidates": 1}, cache=cache, best_combo_regrade=True)
            row = regrade["results"][0]
            row["trio_id"] = candidate["trio_id"]
            reevaluated.append(row)
        combined = regrade
        combined.update(request=request, results=sorted(reevaluated, key=rank_key), battery_cells=extra,
                        run_id=digest({"request": request, "dependencies": combined["dependencies"]}),
                        best_combo_comparison={**current["best_combo_comparison"], "scope": "current_batch"})
        off_meta = {}
        for row in (*previous["off_meta_viable_teams"]["teams"], *current["off_meta_viable_teams"]["teams"]):
            off_meta[row["team_id"]] = row
        combined["off_meta_viable_teams"] = {**current["off_meta_viable_teams"],
            "teams": [off_meta[row["team_id"]] for row in combined["results"] if row["team_id"] in off_meta]}
    else:
        combined = experiment_request(catalog, request, cache=cache)
    combined["original_team_id"] = None
    for row in combined["results"]:
        row.pop("paired_delta_bounds_vs_original_same_policy", None)
        row["edit"] = {"kind": "cumulative_discovery_finalist"}
    coverage = deepcopy(current["coverage"])
    coverage["scope"] = "all_completed_discovery_batches_not_only_retained_finalists"
    combined["coverage"] = coverage
    for key in ("interface", "opponent_generation"):
        if key in current:
            combined[key] = deepcopy(current[key])
    combined["limits"].extend(limit for limit in current["limits"] if limit not in combined["limits"])
    history = previous.get("discovery_history", {})
    forms = coverage["form_coverage"]["cumulative_represented_form_ids"]
    combined["discovery_history"] = {"source_request": deepcopy(source_request),
        "scope_sha256": digest(_scope(source_request)), "evaluated_form_ids": forms,
        "discovery_run_ids": list(dict.fromkeys([*history.get("discovery_run_ids", [previous["run_id"]]), current["run_id"]])),
        "current_batch_run_id": current["run_id"], "parent_report_run_id": previous["run_id"],
        "current_cell_visits_including_finalist_reevaluation": visits + extra,
        "holdout_used_for_selection": False,
        "caller_supplied_history_independently_authenticated": False}
    combined["limits"].append("Cumulative finalists were selected across matched discovery runs; forms were represented in limited contexts, not exhaustively optimized. Historical report origin is caller supplied.")
    return combined

"""Explicit opt-in, in-memory evaluation of reviewed human decision evidence."""
from datetime import date
import json

from .experiments import obj, text_id
from .decision_evidence import load_events, scope_events
from .shield_model import evaluate_temporally
from .action_evidence import read_opportunities, scope_opportunities
from .action_model import evaluate_actions
from .move_cast_evidence import read_casts, select_casts
from .move_cast_model import evaluate_casts


def behavior_report(catalog, request):
    obj(request, {"kind", "records", "scope", "reviewed", "permission_to_analyze"},
        {"kind", "records", "scope", "reviewed", "permission_to_analyze"})
    if request["reviewed"] is not True or request["permission_to_analyze"] is not True:
        raise ValueError("Reviewed evidence and explicit permission to analyze are required")
    scope = dict(obj(request["scope"], {"format_id", "league", "source_kind", "role", "as_of",
                                      "rating_min", "rating_max", "max_age_days", "species"},
                     {"format_id", "league", "source_kind", "role", "as_of"}))
    scope["as_of"] = date.fromisoformat(text_id(scope["as_of"]))
    records = request["records"]
    if type(records) is not list or len(records) > 50000:
        raise ValueError("records must be an array of up to 50,000 reviewed events")
    lines = [json.dumps(row, allow_nan=False) for row in records]
    kind = request["kind"]
    if kind == "shield":
        if "species" in scope:
            raise ValueError("Species filtering is only available for cast records")
        all_rows = load_events(lines)
        selected = scope_events(all_rows, **scope)
        result = evaluate_temporally(selected)
    elif kind in {"charge_timing", "switch", "switch_timing"}:
        if "species" in scope:
            raise ValueError("Species filtering is only available for cast records")
        all_rows = read_opportunities(lines)
        selected = scope_opportunities(all_rows, kind="switch_timing" if kind == "switch" else kind, **scope)
        result = evaluate_actions(selected)
    elif kind == "cast":
        if "species" not in scope:
            raise ValueError("Cast evaluation requires an explicit species")
        all_rows = read_casts(lines)
        selected = select_casts(all_rows, **scope)
        result = evaluate_casts(selected, catalog)
    else:
        raise ValueError("kind must be shield, charge_timing, switch_timing or cast")
    return {"kind": kind, "scope": request["scope"], "input_events": len(all_rows),
            "selected_events": len(selected), "evaluation": result,
            "saved_or_exported": False, "automatic_training_enabled": False,
            "population_calibration_verified": False,
            "limitations": ["Source rights and reviewer declarations are not independently authenticated.",
                            "Event IDs alone cannot detect undeclared cross-uploaded copies.",
                            "Observational within-source scores do not establish population behavior."]}

"""Project independently evaluated teams onto explicit ownership, without ranking."""
import json

from .build_priorities import MovesetInquiry, assess_readiness
from .experiments import obj, parse_team, text_id
from .roster import load_roster_json, verify_specimen_moves


def validate_roster(catalog, data):
    roster = load_roster_json(json.dumps(data))
    for flag in roster.flags:
        if flag.species_id not in catalog.species and flag.ownership_state != "owned_form_unresolved":
            raise ValueError("Unknown exact roster form: " + flag.species_id)
    return roster


def roster_diagnostics(catalog, data):
    """Keep submitted facts intact while making catalog conflicts inspectable."""
    roster = validate_roster(catalog, data)
    checks = verify_specimen_moves(roster, catalog)
    conflicts = [row for row in checks if row["status"] in
                 {"moveset_source_conflict", "form_not_in_pinned_source"}]
    return {"status": "source_conflicts" if conflicts else "schema_validated",
            "source_compatible": not conflicts, "specimen_checks": list(checks),
            "conflicts": conflicts, "flag_count": len(roster.flags),
            "specimen_count": len(roster.specimens), "roster_saved": False,
            "note": "Source compatibility alone does not verify ownership evidence, equipped moves, CP, build readiness or current eligibility."}


def overlay_request(catalog, payload):
    obj(payload, {"format_id", "teams", "roster"}, {"format_id", "teams", "roster"})
    format_id = text_id(payload["format_id"])
    roster = validate_roster(catalog, payload["roster"])
    teams = payload["teams"]
    if type(teams) is not list or not 1 <= len(teams) <= 200:
        raise ValueError("Supply 1..200 independently discovered teams")
    conflicts = {row["specimen_id"] for row in verify_specimen_moves(roster, catalog)
                 if row["status"] in {"moveset_source_conflict", "form_not_in_pinned_source"}}
    output, seen = [], set()
    for row in teams:
        obj(row, {"team_id", "team"}, {"team_id", "team"})
        team_id = text_id(row["team_id"])
        if team_id in seen:
            raise ValueError("Duplicate team ID")
        seen.add(team_id)
        team = parse_team(catalog, row["team"])
        members = []
        for slot, build in enumerate(team):
            inquiry = MovesetInquiry(build.species_id, build.fast_move, build.charged_moves, format_id)
            check = assess_readiness([inquiry], roster, catalog, format_id=format_id)["readiness_checks"][0]
            exact = [s for s in roster.specimens_for(build.species_id)
                     if s.specimen_id not in conflicts and s.move_evidence != "unknown"
                     and s.fast_move == build.fast_move
                     and set(build.charged_moves) <= set(s.charged_moves)
                     and (build.ivs is None or s.ivs == build.ivs)]
            members.append({**check, "slot": slot, "requested_ivs": build.ivs,
                "moves_and_requested_ivs_confirmed": bool(exact),
                "iv_comparison": "explicit_ivs" if build.ivs is not None else "reference_build_not_compared",
                "matching_specimen_ids": [s.specimen_id for s in exact]})
        output.append({"team_id": team_id, "members": members,
                       "all_forms_owned": all(m["ownership_state"] == "owned_confirmed" for m in members),
                       "all_moves_and_requested_ivs_confirmed": all(m["moves_and_requested_ivs_confirmed"] for m in members)})
    return {"status": "post_discovery_ownership_overlay", "teams_in_input_order": output,
            "roster_diagnostics": roster_diagnostics(catalog, payload["roster"]),
            "eligible_for_strategic_ranking": False, "discovery_modified": False,
            "roster_saved": False, "limits": [
                "Only supplied candidates are checked; missing owned teams were not searched by this overlay.",
                "Unknown ownership is not absence. Form ownership alone does not confirm moves or build readiness.",
                "Matching moves and IVs do not establish CP, level, cup legality or parity with a simulated reference build.",
                "No investment costs, build priorities or calibrated recommendations are inferred."]}

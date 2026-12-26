"""Lead-matchup switch exceptions from modeled 1-shield duels.

The ordinary plan is: if the lead is losing, swap to the second member.
Exceptions are only listed when that ordinary plan is the wrong modeled call.
These duels are a screen, not a full 3v3 result or a live timing claim.
"""
from __future__ import annotations

from .catalog import load_reference_cpm
from .experiments import parse_team
from .lead_duel import duel
from .rulesets import ruleset_preflight


ORDINARY_PLAN = "If the lead is losing, swap to the second member."


def _losing(outcome):
    return outcome == "LL"


def _winning(outcome):
    return outcome in {"WW", "WD", "DW"}


def _label(catalog, species_id):
    row = catalog.species.get(species_id)
    return row["speciesName"] if row else species_id


def switch_exceptions(catalog, team, scenarios, *, ruleset_id="ordinary_great_1500_v1",
                      format_id="great-hypothesis", max_exceptions=4):
    if not team or len(team) != 3:
        raise ValueError("Switch exceptions need a complete three-member team")
    rules = ruleset_preflight({"format_id": format_id, "ruleset_id": ruleset_id}, catalog=catalog)
    cpms = load_reference_cpm()
    own = parse_team(catalog, team)
    cache = {}

    def screen(member, enemy):
        key = (member.species_id, member.fast_move, member.charged_moves,
               enemy.species_id, enemy.fast_move, enemy.charged_moves)
        if key not in cache:
            cache[key] = duel(catalog, member, enemy, cpms, rules, 1)
        return cache[key]

    leads = []
    seen = set()
    for scenario in scenarios or []:
        members = scenario.get("team") if isinstance(scenario, dict) else None
        if not members:
            continue
        lead = members[0]
        sid = lead.get("species_id") if isinstance(lead, dict) else None
        if not sid or sid in seen:
            continue
        seen.add(sid)
        try:
            enemy = parse_team(catalog, members)[0]
        except (ValueError, KeyError, TypeError):
            continue
        leads.append((sid, enemy, scenario.get("id")))

    exceptions = []
    screened = []
    for sid, enemy, scenario_id in leads:
        lead_out = screen(own[0], enemy)
        safe_out = screen(own[1], enemy)
        closer_out = screen(own[2], enemy)
        row = {
            "opponent_lead": sid,
            "opponent_lead_name": _label(catalog, sid),
            "scenario_id": scenario_id,
            "lead_duel": lead_out,
            "safe_swap_duel": safe_out,
            "closer_duel": closer_out,
        }
        screened.append(row)
        if lead_out in {"??", "?"}:
            continue
        if _winning(lead_out) and _losing(safe_out):
            exceptions.append({
                **row,
                "kind": "stay_in",
                "text": f"Stay in vs {_label(catalog, sid)} — the lead wins the modeled 1-shield duel.",
            })
        elif _losing(lead_out) and _losing(safe_out) and not _losing(closer_out) and closer_out not in {"??", "?"}:
            exceptions.append({
                **row,
                "kind": "swap_to_closer",
                "text": (
                    f"Vs {_label(catalog, sid)}, swap to {_label(catalog, own[2].species_id)} "
                    f"instead of {_label(catalog, own[1].species_id)}."
                ),
            })
        elif _losing(lead_out) and _losing(safe_out) and _losing(closer_out):
            exceptions.append({
                **row,
                "kind": "no_safe_swap",
                "text": (
                    f"Vs {_label(catalog, sid)}, neither back member wins the modeled duel. "
                    "Stay in and keep a shield if the closer still needs alignment."
                ),
            })
        if len(exceptions) >= max_exceptions:
            break

    return {
        "status": "switch_exceptions",
        "ordinary_plan": ORDINARY_PLAN,
        "exceptions": exceptions[:max_exceptions],
        "screened_leads": screened,
        "duel_basis": "native_1shield_lead_duel_both_cmp_branches",
        "full_3v3_result": False,
        "eligible_for_strategic_ranking": False,
        "limits": [
            "These are modeled 1v1 screens with reference or submitted moves, not full 3v3 outcomes.",
            "Unknown opponent moves use the submitted scenario equipment.",
            "Switch-clock timing is not claimed.",
        ],
    }

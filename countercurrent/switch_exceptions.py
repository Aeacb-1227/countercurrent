"""Lead-matchup switch exceptions from modeled full 3v3 counterfactuals.

The ordinary plan is: if the lead is losing, swap to the second member.
Exceptions are listed only when that ordinary plan is the wrong modeled call
on the same native 3v3 engine used for team scoring. These are still finite
policy comparisons, not a live timing claim or a ladder ranking.
"""
from __future__ import annotations

from .catalog import load_reference_cpm
from .experiment_cache import digest
from .experiments import BATTLE_CMP_TIE, POLICIES, battle_cell, parse_team, team_json
from .rulesets import ruleset_preflight


ORDINARY_PLAN = "If the lead is losing, swap to the second member."
DEFAULT_OWN_POLICY = "whole_battle"
DEFAULT_OPPONENT_POLICY = "protect_cheap"
CAP = 900


def _label(catalog, species_id):
    row = catalog.species.get(species_id)
    return row["speciesName"] if row else species_id


def _utility(cell):
    if not isinstance(cell, dict) or cell.get("utility") is None:
        return None
    return float(cell["utility"])


def switch_exceptions(catalog, team, scenarios, *, ruleset_id="ordinary_great_1500_v1",
                      format_id="great-hypothesis", max_exceptions=4,
                      own_policy=DEFAULT_OWN_POLICY, opponent_policy=DEFAULT_OPPONENT_POLICY,
                      seed=0):
    if not team or len(team) != 3:
        raise ValueError("Switch exceptions need a complete three-member team")
    if own_policy not in POLICIES:
        raise ValueError("Unknown own switch-exception policy")
    if opponent_policy not in POLICIES:
        raise ValueError("Unknown opponent switch-exception policy")
    if type(seed) is not int or seed < 0:
        raise ValueError("Switch-exception seed must be a nonnegative integer")
    rules = ruleset_preflight({"format_id": format_id, "ruleset_id": ruleset_id}, catalog=catalog)
    cpms = load_reference_cpm()
    own = parse_team(catalog, team)
    cache = {}

    def play(own_team, enemy, switch):
        key = digest([team_json(own_team), team_json(enemy), switch, own_policy,
                      opponent_policy, seed, rules["ruleset_id"]])
        if key not in cache:
            cache[key] = battle_cell(
                catalog, own_team, enemy, own_policy, opponent_policy, seed, BATTLE_CMP_TIE,
                CAP, cpms, ruleset=rules, own_switch=switch)
        return cache[key]

    leads = []
    seen = set()
    for scenario in scenarios or []:
        members = scenario.get("team") if isinstance(scenario, dict) else None
        if not members:
            continue
        try:
            enemy = parse_team(catalog, members)
        except (ValueError, KeyError, TypeError):
            continue
        marker = tuple(
            (row["species_id"], row["fast_move"], tuple(row["charged_moves"]),
             tuple(row.get("ivs") or ()), row.get("level"), row.get("mega_level"))
            for row in team_json(enemy)
        )
        if marker in seen:
            continue
        seen.add(marker)
        leads.append((enemy[0].species_id, enemy, scenario.get("id")))

    exceptions = []
    screened = []
    closer_order = (own[0], own[2], own[1])
    for sid, enemy, scenario_id in leads:
        stay_cell = play(own, enemy, "stay")
        second_cell = play(own, enemy, "swap_first")
        closer_cell = play(closer_order, enemy, "swap_first")
        stay_u, second_u, closer_u = _utility(stay_cell), _utility(second_cell), _utility(closer_cell)
        row = {
            "opponent_lead": sid,
            "opponent_lead_name": _label(catalog, sid),
            "scenario_id": scenario_id,
            "stay_utility": stay_u,
            "swap_to_second_utility": second_u,
            "swap_to_closer_utility": closer_u,
            "stay_status": stay_cell.get("status"),
            "swap_to_second_status": second_cell.get("status"),
            "swap_to_closer_status": closer_cell.get("status"),
        }
        screened.append(row)
        if stay_u is None or second_u is None:
            continue
        if stay_u > second_u:
            exceptions.append({
                **row,
                "kind": "stay_in",
                "text": (
                    f"Stay in vs {_label(catalog, sid)} — staying scores {stay_u:g} in the modeled 3v3, "
                    f"better than swapping to {_label(catalog, own[1].species_id)} ({second_u:g})."
                ),
            })
        elif closer_u is not None and closer_u > second_u:
            exceptions.append({
                **row,
                "kind": "swap_to_closer",
                "text": (
                    f"Vs {_label(catalog, sid)}, swap to {_label(catalog, own[2].species_id)} "
                    f"instead of {_label(catalog, own[1].species_id)} "
                    f"({closer_u:g} vs {second_u:g} modeled 3v3 utility)."
                ),
            })
        elif second_u < 1 and (closer_u is None or closer_u < 1) and stay_u < 1:
            exceptions.append({
                **row,
                "kind": "no_safe_swap",
                "text": (
                    f"Vs {_label(catalog, sid)}, neither staying nor swapping to a back member "
                    "wins the modeled 3v3. Keep a shield if the closer still needs alignment."
                ),
            })
        if len(exceptions) >= max_exceptions:
            break

    return {
        "status": "switch_exceptions",
        "ordinary_plan": ORDINARY_PLAN,
        "exceptions": exceptions[:max_exceptions],
        "screened_leads": screened,
        "screened_count": len(screened),
        "duel_basis": "native_3v3_stay_vs_swap_second_vs_swap_closer",
        "own_policy": own_policy,
        "opponent_policy": opponent_policy,
        "seed": seed,
        "full_3v3_result": True,
        "eligible_for_strategic_ranking": False,
        "limits": [
            "These comparisons use the native 3v3 engine with the declared policies and seed.",
            "Unknown opponent moves use the submitted scenario equipment.",
            "Switch-clock timing is not claimed.",
            "A finite policy comparison is not a live coaching guarantee or a ladder ranking.",
        ],
    }

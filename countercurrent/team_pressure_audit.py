"""Source-only, roster-blind, reproducible Great League team pressure audit.

This is NOT a battle simulator or a ranked recommendation. It describes source-
declared attack timing, first-hit reference damage, CMP and type coverage, plus
which threats lose all super-effective charged coverage when one teammate faints.
It never infers a complete opponent moveset or a player's roster.

Current-format eligibility, opponent behavior, 2026 full-3v3 mechanics and
human win probabilities must be independently validated elsewhere.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from math import ceil

from .catalog import Catalog, battle_stats, best_legal_level, load_reference_cpm, representative_stats
from .public_knowledge import public_combat_options
from .rulesets import RULESET_ID, require_format_forms, ruleset_preflight
from .team_coaching_contracts import TeamMember, validate_source_team_member, validate_distinct_source_species
from .trait_index import SPECIAL_STATE_FORMS
from research_engine.battle_state_core import (
    Combatant, Move, SpecialMechanicRequired, ordinary_damage, type_effectiveness,
)
from research_engine.public_combat import attack_priority

_MAX_THREATS = 100


def _dynamic(p):
    return bool(p["speciesId"] in SPECIAL_STATE_FORMS or p.get("formChange") or
                p.get("extraChargedMoves") or p.get("nativeStatBuffs") or
                "mega" in p.get("tags", ()))


def _object(value, allowed: set[str], *, required: set[str]) -> dict:
    if type(value) is not dict or set(value) - allowed or not required <= set(value):
        raise ValueError("Unexpected or missing team-audit object fields")
    return value


def _str(value) -> str:
    if type(value) is not str or not value.strip():
        raise ValueError("Nonempty exact source identifier required")
    return value


def _ivs(value) -> tuple[int, int, int]:
    if type(value) is not list or len(value) != 3 or any(
            type(v) is not int or not 0 <= v <= 15 for v in value):
        raise ValueError("IVs must be an array of three integers in 0..15")
    return tuple(value)


def _member(raw: dict, catalog: Catalog, cpms, ruleset):
    raw = _object(raw, {"species_id", "fast_move", "charged_moves", "ivs"},
                  required={"species_id", "fast_move", "charged_moves"})
    species_id = _str(raw["species_id"])
    fast = _str(raw["fast_move"])
    charges = raw["charged_moves"]
    if (type(charges) is not list or not 1 <= len(charges) <= 2 or
            any(type(m) is not str or not m.strip() for m in charges)):
        raise ValueError("One or two exact charged moves required")
    member = TeamMember(species_id, fast, tuple(charges))
    validate_source_team_member(catalog, member)
    p = catalog.species[species_id]
    cap = ruleset['cp_cap']
    require_format_forms(catalog, [species_id], ruleset, context='Pressure-audit member')
    if "ivs" in raw:
        spread = _ivs(raw["ivs"])
        stats = (battle_stats(p, spread, 50, cpms) if cap is None else
                 best_legal_level(p, spread, cpms, cp_cap=cap))
        if stats is None:
            raise ValueError("No eligible 1500-CP level for exact IVs")
        stats_origin = "explicit_ivs_max_cp_level"
    else:
        stats = (battle_stats(p, (15,15,15), 50, cpms) if cap is None else
                 representative_stats(p, cpms, f'cp{cap}'))
        if cap is not None and stats.cp > cap or stats.level > 50 or stats.level < p.get("levelFloor", 1):
            raise ValueError("Published reference is not valid at the given CP cap")
        stats_origin = "pvpoke_published_reference_not_owner_ivs"
    fast_move = Move.from_gm(catalog.moves[fast])
    if not fast_move.is_fast or fast_move.energy_gain <= 0:
        raise ValueError("Source fast move has no positive energy gain")
    charged_moves = tuple(Move.from_gm(catalog.moves[c]) for c in charges)
    if any(not m.is_charged for m in charged_moves):
        raise ValueError("A selected charged move has no energy cost")
    dynamic = _dynamic(p)
    return member, stats, stats_origin, fast_move, charged_moves, dynamic


def _fighter(p: dict, stats) -> Combatant:
    return Combatant(
        species_id=p["speciesId"], types=tuple(p["types"]),
        attack=stats.attack, defense=stats.defense, hp=stats.hp,
        max_hp=stats.hp, shadow=("shadow" in p.get("tags", ())),
    )


def _damage_or_unknown(attacker, defender, move: Move, *, dynamic: bool):
    if dynamic or move.power <= 0:
        return None
    try:
        return ordinary_damage(attacker, defender, move)
    except SpecialMechanicRequired:
        return None


def _move_effect(move: Move) -> dict | None:
    if (move.buffs == (0, 0) and move.buffs_self == (0, 0) and
            move.buffs_opponent == (0, 0)):
        return None
    return {
        "buffs": list(move.buffs),
        "buffs_self": list(move.buffs_self),
        "buffs_opponent": list(move.buffs_opponent),
        "target": move.buff_target,
        "apply_chance": move.buff_apply_chance,
        "not_simulated": True,
    }


def audit_team_request(catalog: Catalog, payload: dict) -> dict:
    """Audit an explicit hypothetical trio versus unweighted, named threats.

    Threats are not learned, weighted, selected, owned or implicitly verified
    by this function. All opponent IVs use published source reference spreads.
    """
    payload = _object(payload, {"format_id", "cp_cap", "ruleset_id", "team", "threats"},
                      required={"format_id", "team", "threats"})
    fmt = _str(payload["format_id"])
    # Preserve the historical source-only label contract: the label is not
    # live legality. An explicit ruleset controls the actual reference stats.
    identity = payload.get('ruleset_id', RULESET_ID)
    ruleset = ruleset_preflight({'format_id':'research-hypothesis','ruleset_id':identity,
        **({'cp_cap':payload['cp_cap']} if 'cp_cap' in payload else {})},catalog=catalog)
    raw_team = payload["team"]
    raw_threats = payload["threats"]
    if type(raw_team) is not list or len(raw_team) != 3:
        raise ValueError("An ordered three-member team is required")
    if (type(raw_threats) is not list or
            not 1 <= len(raw_threats) <= _MAX_THREATS or
            any(type(s) is not str or not s.strip() for s in raw_threats) or
            len(set(raw_threats)) != len(raw_threats)):
        raise ValueError("Provide 1..100 distinct exact source threat IDs")
    for source_id in raw_threats:
        if source_id not in catalog.species:
            raise ValueError("Unknown pinned opponent form: " + source_id)
    cpms = load_reference_cpm()
    team = tuple(_member(raw, catalog, cpms, ruleset) for raw in raw_team)
    validate_distinct_source_species(catalog, tuple(entry[0] for entry in team))
    fighter_team = tuple(
        _fighter(catalog.species[member.species_id], stats)
        for member, stats, _, _, _, _ in team
    )
    team_output = []
    for member, stats, origin, fast, charges, dynamic in team:
        source = catalog.species[member.species_id]
        move_rows = []
        for move in charges:
            count = ceil(move.energy_cost / fast.energy_gain)
            move_rows.append({
                "move_id": move.move_id,
                "energy_cost": move.energy_cost,
                "first_charge_fast_attacks": count,
                "first_charge_turns": count * fast.turns,
                "two_consecutive_charges_energy_only_turns": (
                    ceil(2 * move.energy_cost / fast.energy_gain) * fast.turns),
                "effect": _move_effect(move),
                "source_elite_flag": move.move_id in source.get("eliteMoves", ()),
                "source_legacy_flag": move.move_id in source.get("legacyMoves", ()),
            })
        team_output.append({
            "species_id": member.species_id,
            "source_released_flag": source.get("released"),
            "stats_origin": origin,
            "reference_or_explicit_stats": {
                "ivs": list(stats.ivs), "level": stats.level, "cp": stats.cp,
                "attack": round(stats.attack, 5),
                "defense": round(stats.defense, 5), "hp": stats.hp,
            },
            "fast_move_id": fast.move_id,
            "fast_move_turns": fast.turns,
            "fast_move_energy_gain": fast.energy_gain,
            "charged_moves": move_rows,
            "dynamic_mechanics_unverified": dynamic,
        })
    threat_output = []
    for opponent_id in raw_threats:
        p = catalog.species[opponent_id]
        cap = ruleset['cp_cap']
        require_format_forms(catalog, [opponent_id], ruleset, context='Pressure-audit threat')
        opp_stats = (battle_stats(p, (15,15,15), 50, cpms) if cap is None else
                     representative_stats(p, cpms, f'cp{cap}'))
        if cap is not None and opp_stats.cp > cap or opp_stats.level > 50 or opp_stats.level < p.get("levelFloor", 1):
            raise ValueError("Invalid published opponent reference: " + opponent_id)
        opp = _fighter(p, opp_stats)
        dynamic_opponent = _dynamic(p)
        opposing_stats = None if dynamic_opponent else public_combat_options(
            catalog, opponent_id, cpms, ruleset)
        potential = [
            Move.from_gm(catalog.moves[m])
            for m in p["fastMoves"] + p["chargedMoves"]
        ]
        coverage = []
        for (member, _, _, fast, charges, dynamic), fighter in zip(
                team, fighter_team):
            choices = []
            for move in charges:
                mult = type_effectiveness(move.move_type, p["types"])
                choices.append({
                    "move_id": move.move_id,
                    "type_multiplier": round(mult, 6),
                    "reference_neutral_stage_unshielded_damage":
                        _damage_or_unknown(fighter, opp, move,
                                           dynamic=dynamic or dynamic_opponent),
                })
            super_effective = any(
                m["type_multiplier"] > 1.000001 for m in choices)
            worst_potential = max((
                type_effectiveness(move.move_type,
                                   catalog.species[member.species_id]["types"])
                for move in potential
            ), default=None)
            coverage.append({
                "species_id": member.species_id,
                "fast_attack_type_multiplier": round(
                    type_effectiveness(fast.move_type, p["types"]), 6),
                "charged": choices,
                "has_super_effective_charged_option": super_effective,
                "max_potential_incoming_source_move_multiplier": (
                    round(worst_potential, 6) if worst_potential is not None
                    else None),
                "cmp_vs_published_opponent_reference": (
                    None if dynamic or dynamic_opponent else
                    "wins" if fighter.attack > opp.attack else
                    "loses" if fighter.attack < opp.attack else "ties"),
                "cmp_across_opposing_attack_range": (
                    attack_priority(fighter.attack, opposing_stats.attack_range)
                    if not dynamic and opposing_stats is not None else "unknown"),
            })
        strong = [x["species_id"] for x in coverage
                  if x["has_super_effective_charged_option"]]
        threat_output.append({
            "species_id": opponent_id,
            "source_released_flag": p.get("released"),
            "opponent_ivs_origin": "pvpoke_published_reference",
            "opponent_reference_ivs": list(opp_stats.ivs),
            "opponent_source_attack_range": (
                list(opposing_stats.attack_range) if opposing_stats is not None else None),
            "opponent_moves_equipped": "unknown",
            "potential_source_move_pool_not_equipped_moves":
                [x.move_id for x in potential],
            "dynamic_mechanics_unverified": dynamic_opponent,
            "members": coverage,
            "super_effective_charged_answers": strong,
            "super_effective_answer_count": len(strong),
            "sole_super_effective_answer_if_any":
                strong[0] if len(strong) == 1 else None,
            "single_point_type_coverage_if_member_faints":
                strong[0] if len(strong) == 1 else None,
            "no_super_effective_charged_option": not strong,
            "note": ("Type coverage is NOT a 1v1 winner or team win probability. "
                     "Neutral pressure, shields, fast attacks, switching and "
                     "opponent equipped moves can reverse outcomes."),
        })
    source_hash = hashlib.sha256(json.dumps(
        catalog.raw, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")).hexdigest()
    return {
        "status": "source_only_static_team_pressure_audit",
        "format_id_unverified_live_rules": fmt,
        "cp_cap": ruleset['cp_cap'], 'ruleset_id': ruleset['ruleset_id'],
        "source": "pinned_pvpoke_gamemaster_not_independent_live_niantic",
        "pinned_catalog_canonical_sha256": source_hash,
        "ownership_overlay_loaded": False,
        "live_format_legality_verified": False,
        "opponent_population_weights_used": False,
        "full_3v3_simulations_run": False,
        "eligible_for_strategic_ranking": False,
        "team": team_output, "threats": threat_output,
        "caveats": [
            "A source-defined attack is not necessarily currently obtainable or equipped.",
            "Opponent sample is a caller-supplied unweighted list, not a random GBL sample.",
            "The reference CMP relation uses one sample. The source Attack range gives a guaranteed priority only when the working Attack is strictly outside it. An overlap leaves the actual relation uncertain.",
            "First/two-charge turn counts are energy milestones, not turn-queue or CMP simulations.",
            "Dynamic forms and special moves require separately validated mechanics.",
            "A sole super-effective option is a coverage risk flag, never proof of an unwinnable backline.",
        ],
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Roster-blind source-only team timing/coverage/CMP audit")
    parser.add_argument("--request", required=True,
                        help="JSON containing format_id, team and explicit threat IDs")
    args = parser.parse_args(argv)
    with open(args.request, encoding="utf-8") as stream:
        payload = json.load(stream)
    result = audit_team_request(Catalog.pinned(), payload)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


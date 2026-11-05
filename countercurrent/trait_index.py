"""Roster-blind, move-specific factual trait index across ALL pinned source forms.

Traits describe measurable mechanics, not viability, live legality, ownership,
or strategic win rates. They are computed for an exact species/form and either
the species itself or ONE concrete source-declared moveset.

No PvPoke ranks, usage, scarcity, or owner collection may filter the universe.
There is no silent exclusion of unreleased or unusual forms; a search can be
paged using a stable source-version-checked cursor.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from hashlib import sha256
from itertools import combinations
from heapq import merge
import json
from math import ceil, isfinite

from .catalog import Catalog, load_reference_cpm, representative_stats
from research_engine.battle_state_core import type_effectiveness

SPECIAL_STATE_FORMS = frozenset({
    "aegislash", "aegislash_shield", "aegislash_blade",
    "mimikyu", "mimikyu_busted", "cramorant", "smeargle",
    "morpeko_full_belly", "morpeko_hangry",
    "minior_core", "minior_meteor",
})

TYPES = (
    "normal", "fire", "water", "electric", "grass", "ice", "fighting",
    "poison", "ground", "flying", "psychic", "bug", "rock", "ghost",
    "dragon", "dark", "steel", "fairy",
)
DEFENSIVE_PROFILES = tuple((x,) for x in TYPES) + tuple(combinations(TYPES, 2))
CONTEXT_TRAITS = {
    "safe_switch": "Requires opponent team, lead, shield and switch-state counterfactuals",
    "reliable_closer": "Requires shields, energy, opponent backline and policy modeling",
    "lead_pressure": "Requires the lead distribution and 2026 action timing replay",
    "core_breaker": "Requires a specified opponent core and paired full-team tests",
    "lure_fit": "Requires your other two team members and opponent switch behavior",
    "backup_fire_response": "Requires the full team, actual moves and survival conditions",
    "shield_dependency": "Requires paired 0/1/2-shield full-battle comparisons",
    "stored_energy_value": "Requires switch/energy states and battle counterfactuals",
    "cmp_reliability": "Requires opponent IV distributions and charge timing",
    "anti_meta": "Requires independently sampled format/date/Elo opponent data",
    "matchup_consistency": "Requires human-behavior variation and held-out replays",
    "alignment_resilience": "Requires full 3v3 switch/reveal policy stress tests",
    "debuff_synergy": "Requires whether the target remains to benefit from stages",
}

@dataclass(frozen=True)
class TraitSpec:
    id: str
    scope: str  # species or loadout
    nature: str  # helpful, risk, tradeoff or descriptive, never a strategic rank
    definition: str


SPECS = (
    TraitSpec("single_type", "species", "descriptive", "One ordinary defensive type"),
    TraitSpec("dual_type", "species", "descriptive", "Two ordinary defensive types"),
    TraitSpec("shadow_form", "species", "tradeoff", "Source form has shadow tag; damage trade-offs need context"),
    TraitSpec("mega_form", "species", "descriptive", "Source form has mega tag; live cup legality unverified"),
    TraitSpec("source_unreleased", "species", "risk", "Pinned source released flag is false"),
    TraitSpec("form_change_route", "species", "tradeoff", "Source form-change mechanic, requires full-state modeling"),
    TraitSpec("extra_charged_route", "species", "tradeoff", "Source extra charged move requires special rules"),
    TraitSpec("needs_mechanics_review", "species", "risk", "Special form, extra move, or nonordinary source move"),
    TraitSpec("double_weakness", "species", "risk", "At least one attacking type multiplies by >2x"),
    TraitSpec("five_plus_resistances", "species", "helpful", "Resists at least five of the eighteen attacking types"),
    TraitSpec("four_plus_weaknesses", "species", "risk", "Weak to at least four of the eighteen attacking types"),
    TraitSpec("reference_gl_bulk_ge_20000", "species", "helpful", "PvPoke 1500-CP reference Defense times HP >= 20000"),
    TraitSpec("reference_gl_bulk_below_14000", "species", "risk", "PvPoke 1500-CP reference Defense times HP < 14000"),
    TraitSpec("reference_gl_attack_ge_125", "species", "tradeoff", "PvPoke 1500-CP reference Attack >= 125; not guaranteed CMP"),
    TraitSpec("reference_gl_hp_ge_160", "species", "helpful", "PvPoke 1500-CP reference HP >= 160"),
    TraitSpec("fast_one_turn", "loadout", "tradeoff", "Selected Fast Attack takes one turn"),
    TraitSpec("fast_four_plus_turns", "loadout", "tradeoff", "Selected Fast Attack occupies four or more turns"),
    TraitSpec("fast_five_turns", "loadout", "tradeoff", "Selected Fast Attack occupies five turns"),
    TraitSpec("fast_ept_ge_4", "loadout", "helpful", "Selected Fast Attack generates >=4 energy per turn"),
    TraitSpec("fast_ept_ge_4_5", "loadout", "helpful", "Selected Fast Attack generates >=4.5 energy per turn"),
    TraitSpec("fast_dpt_ge_3", "loadout", "helpful", "Fast Attack base power/turn >=3 before STAB and damage formula"),
    TraitSpec("fast_dpt_below_2", "loadout", "tradeoff", "Fast Attack base power/turn <2 before STAB"),
    TraitSpec("first_charge_le_8_turns", "loadout", "helpful", "Any equipped Charged Attack ready in <=8 Fast Attack turns"),
    TraitSpec("first_charge_le_10_turns", "loadout", "helpful", "Any equipped Charged Attack ready in <=10 Fast Attack turns"),
    TraitSpec("first_charge_ge_16_turns", "loadout", "risk", "Earliest equipped Charged Attack takes >=16 Fast Attack turns"),
    TraitSpec("charge_cost_le_35", "loadout", "helpful", "At least one equipped Charged Attack costs <=35 energy"),
    TraitSpec("charge_cost_le_45", "loadout", "helpful", "At least one equipped Charged Attack costs <=45 energy"),
    TraitSpec("charge_power_ge_90", "loadout", "tradeoff", "At least one equipped Charged Attack has base power >=90"),
    TraitSpec("high_power_charge_le_45_energy", "loadout", "helpful", "Equipped attack has >=90 base power and <=45 energy cost"),
    TraitSpec("bait_nuke_energy_gap_10", "loadout", "tradeoff", "Two equipped moves differ >=10 energy and higher-power move >=80"),
    TraitSpec("fast_move_stab", "loadout", "helpful", "Fast Attack matches at least one user type"),
    TraitSpec("charged_move_stab", "loadout", "helpful", "At least one Charged Attack matches a user type"),
    TraitSpec("three_plus_attack_types", "loadout", "helpful", "Fast+Charged Attacks cover three or more distinct attacking types"),
    TraitSpec("only_one_attack_type", "loadout", "risk", "All selected attacks share the same attack type"),
    TraitSpec("two_charged_types", "loadout", "helpful", "Two equipped Charged Attacks have different attacking types"),
    TraitSpec("guaranteed_opponent_attack_drop", "loadout", "tradeoff", "Equipped charged move guarantees opposing Attack stage drop"),
    TraitSpec("guaranteed_opponent_defense_drop", "loadout", "tradeoff", "Equipped charged move guarantees opposing Defense stage drop"),
    TraitSpec("guaranteed_self_attack_boost", "loadout", "helpful", "Equipped charged move guarantees own Attack stage increase"),
    TraitSpec("guaranteed_self_defense_boost", "loadout", "helpful", "Equipped charged move guarantees own Defense stage increase"),
    TraitSpec("guaranteed_self_attack_drop", "loadout", "risk", "Equipped charged move guarantees own Attack stage decrease"),
    TraitSpec("guaranteed_self_defense_drop", "loadout", "risk", "Equipped charged move guarantees own Defense stage decrease"),
    TraitSpec("chance_based_stage_effect", "loadout", "tradeoff", "At least one equipped move has non-guaranteed stage effect"),
    TraitSpec("elite_source_move", "loadout", "risk", "At least one selected move is source flagged Elite; access unverified"),
    TraitSpec("legacy_source_move", "loadout", "risk", "At least one selected move is source flagged legacy; access unverified"),
    TraitSpec("nonordinary_move", "loadout", "risk", "Selected move needs unverified special/mechanic treatment"),
    TraitSpec("selected_fast_unusable", "loadout", "risk", "Pinned fast slot has no positive Fast Attack energy; no standard charge cadence"),
    TraitSpec("neutral_against_90pct_type_profiles", "loadout", "helpful",
              "At least one attack is neutral or better to >=90% of 171 hypothetical mono/dual type profiles"),
    TraitSpec("walled_by_25pct_type_profiles", "loadout", "risk",
              "All attacks resisted by >=25% of 171 hypothetical mono/dual type profiles"),
)

def _definitions() -> dict[str, TraitSpec]:
    data = {item.id: item for item in SPECS}
    for t in TYPES:
        data["weak_to_" + t] = TraitSpec("weak_to_" + t, "species", "risk",
            "Defending against " + t + " attacks deals >1x type-effectiveness damage")
        data["resists_" + t] = TraitSpec("resists_" + t, "species", "helpful",
            "Defending against " + t + " attacks deals <1x type-effectiveness damage")
        data["double_weak_to_" + t] = TraitSpec("double_weak_to_" + t, "species", "risk",
            "Defending against " + t + " attacks deals >2x type-effectiveness damage")
        data["deep_resists_" + t] = TraitSpec("deep_resists_" + t, "species", "helpful",
            "Defending against " + t + " attacks deals <0.5x type-effectiveness damage")
    return data

TRAITS = _definitions()


def trait_definitions() -> dict:
    return {
        "status": "descriptive_fact_based_not_strategic_rankings",
        "species_traits": [
            vars(v) for v in TRAITS.values() if v.scope == "species"],
        "loadout_traits": [
            vars(v) for v in TRAITS.values() if v.scope == "loadout"],
        "contextual_traits_not_auto_assigned": [
            {"id": k, "status": "needs_full_team_or_human_evidence",
             "definition": v}
            for k, v in CONTEXT_TRAITS.items()],
        "thresholds_are_literal_not_population_rank_cutoffs": True,
    }


def _source_hash(catalog: Catalog) -> str:
    return sha256(json.dumps(catalog.raw, sort_keys=True,
                  separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def _special_source(p: dict, catalog: Catalog) -> bool:
    mids = set(p["fastMoves"]) | set(p["chargedMoves"])
    return bool(p["speciesId"] in SPECIAL_STATE_FORMS or
                p.get("formChange") or p.get("extraChargedMoves") or
                any(catalog.moves[mid].get("damageMethod") or
                    catalog.moves[mid].get("isMegaMove") for mid in mids))


def species_traits(catalog: Catalog, p: dict, cpms: tuple) -> dict:
    """Species/form tags independent of equipped moves, with reference-IV labels."""
    types = tuple(x for x in p["types"] if x != "none")
    if not 1 <= len(types) <= 2 or any(x not in TYPES for x in types):
        raise ValueError("Unsupported source species defensive types")
    defensive = {att: type_effectiveness(att, types) for att in TYPES}
    ref = representative_stats(p, cpms)
    tags = set()
    tags.add("single_type" if len(types) == 1 else "dual_type")
    source_tags = set(p.get("tags", ()))
    if "shadow" in source_tags:
        tags.add("shadow_form")
    if "mega" in source_tags:
        tags.add("mega_form")
    if p.get("released") is False:
        tags.add("source_unreleased")
    if p.get("formChange"):
        tags.add("form_change_route")
    if p.get("extraChargedMoves"):
        tags.add("extra_charged_route")
    if _special_source(p, catalog):
        tags.add("needs_mechanics_review")
    if any(mult > 2 for mult in defensive.values()):
        tags.add("double_weakness")
    if sum(mult < 1 for mult in defensive.values()) >= 5:
        tags.add("five_plus_resistances")
    if sum(mult > 1 for mult in defensive.values()) >= 4:
        tags.add("four_plus_weaknesses")
    if ref.defense * ref.hp >= 20000:
        tags.add("reference_gl_bulk_ge_20000")
    if ref.defense * ref.hp < 14000:
        tags.add("reference_gl_bulk_below_14000")
    if ref.attack >= 125:
        tags.add("reference_gl_attack_ge_125")
    if ref.hp >= 160:
        tags.add("reference_gl_hp_ge_160")
    for att, mult in defensive.items():
        if mult > 1:
            tags.add("weak_to_" + att)
        if mult > 2:
            tags.add("double_weak_to_" + att)
        if mult < 1:
            tags.add("resists_" + att)
        if mult < .5:
            tags.add("deep_resists_" + att)
    return {
        "species_id": p["speciesId"],
        "name": p.get("speciesName", p["speciesId"]),
        "types": list(types),
        "source_released_flag": p.get("released"),
        "traits": sorted(tags),
        "defensive_multipliers": {
            t: round(v, 6) for t, v in defensive.items()},
        "reference_cp1500_ivs_not_owner": list(ref.ivs),
        "reference_cp1500": {
            "cp": ref.cp, "level": ref.level,
            "attack": round(ref.attack, 4),
            "defense": round(ref.defense, 4),
            "hp": ref.hp,
            "defense_times_hp": round(ref.defense * ref.hp, 2)},
        "review": {
            "source_legality_not_independently_verified": True,
            "source_released_does_not_certify_live_game": True,
            "mechanical_special_route": _special_source(p, catalog),
        },
    }


def _effect_traits(move: dict) -> set[str]:
    effect = (list(move.get("buffs") or [0, 0]),
              list(move.get("buffsSelf") or [0, 0]),
              list(move.get("buffsOpponent") or [0, 0]))
    flat = sum((x for x in effect), [])
    if not any(flat):
        return set()
    try:
        chance = float(move.get("buffApplyChance") or 0)
    except (ValueError, TypeError):
        raise ValueError("Unrecognized source move stage effect probability")
    if not isfinite(chance) or not 0 <= chance <= 1:
        raise ValueError("Invalid source stage probability")
    if chance < 1:
        return {"chance_based_stage_effect"} if chance > 0 else set()
    if move.get("buffTarget") == "both":
        # Both-target moves such as Obstruct explicitly specify the two
        # vectors. Legacy "buffs" duplicates a self effect and is NOT
        # an additional stage increase.
        if not any((*effect[1], *effect[2])):
            raise ValueError("Both-target move lacks explicit stage vectors")
        own = [float(x) for x in effect[1]]
        opp = [float(x) for x in effect[2]]
    else:
        own = [float(a) + (float(b) if move.get("buffTarget") != "opponent" else 0)
               for a, b in zip(effect[1], effect[0])]
        opp = [float(a) + (float(b) if move.get("buffTarget") == "opponent" else 0)
               for a, b in zip(effect[2], effect[0])]
    tags = set()
    for prefix, vec in (("self", own), ("opponent", opp)):
        if prefix == "self":
            if vec[0] > 0:
                tags.add("guaranteed_self_attack_boost")
            if vec[1] > 0:
                tags.add("guaranteed_self_defense_boost")
            if vec[0] < 0:
                tags.add("guaranteed_self_attack_drop")
            if vec[1] < 0:
                tags.add("guaranteed_self_defense_drop")
        else:
            if vec[0] < 0:
                tags.add("guaranteed_opponent_attack_drop")
            if vec[1] < 0:
                tags.add("guaranteed_opponent_defense_drop")
    return tags


def _coverage_metrics(types: tuple[str, ...]) -> dict[str, float]:
    better = 0
    walled = 0
    for defensive in DEFENSIVE_PROFILES:
        eff = [type_effectiveness(t, defensive) for t in types]
        better += any(x >= 1 for x in eff)
        walled += all(x < 1 for x in eff)
    return {
        "hypothetical_defensive_profiles": len(DEFENSIVE_PROFILES),
        "neutral_or_better_type_profile_fraction": round(better / len(DEFENSIVE_PROFILES), 6),
        "all_attacks_resisted_type_profile_fraction": round(walled / len(DEFENSIVE_PROFILES), 6),
    }


def loadout_traits(catalog: Catalog, p: dict, fast_id: str,
                   charged_ids: tuple[str, ...], species_row: dict,
                   *, coverage_cache: dict | None = None) -> dict:
    """Mechanical facets for this exact fast plus 1/2 charged slot combination."""
    if fast_id not in p["fastMoves"] or not charged_ids or len(charged_ids) > 2 or \
            len(charged_ids) != len(set(charged_ids)) or \
            any(cid not in p["chargedMoves"] for cid in charged_ids):
        raise ValueError("Loadout is not declared in the pinned source")
    fast = catalog.moves[fast_id]
    charges = [catalog.moves[mid] for mid in charged_ids]
    turns = int(fast["turns"])
    energy = float(fast.get("energyGain") or 0)
    if turns <= 0:
        raise ValueError("Positive source fast duration required")
    power = float(fast.get("power") or 0)
    attack_types = tuple(sorted({fast["type"], *(x["type"] for x in charges)}))
    traits = set()
    # Preserve source anomalies such as Transform/Struggle in a fast slot
    # rather than silently excluding their Pokémon or crashing a broad search.
    first_moves = [ceil(float(x["energy"]) / energy) for x in charges] if energy > 0 else []
    first_turns = [v * turns for v in first_moves]
    if energy <= 0:
        traits.add("selected_fast_unusable")
        traits.add("nonordinary_move")
    if turns == 1:
        traits.add("fast_one_turn")
    if turns >= 4:
        traits.add("fast_four_plus_turns")
    if turns == 5:
        traits.add("fast_five_turns")
    if energy / turns >= 4:
        traits.add("fast_ept_ge_4")
    if energy / turns >= 4.5:
        traits.add("fast_ept_ge_4_5")
    if power / turns >= 3:
        traits.add("fast_dpt_ge_3")
    if power / turns < 2:
        traits.add("fast_dpt_below_2")
    if first_turns and min(first_turns) <= 8:
        traits.add("first_charge_le_8_turns")
    if first_turns and min(first_turns) <= 10:
        traits.add("first_charge_le_10_turns")
    if first_turns and min(first_turns) >= 16:
        traits.add("first_charge_ge_16_turns")
    if min(float(x["energy"]) for x in charges) <= 35:
        traits.add("charge_cost_le_35")
    if min(float(x["energy"]) for x in charges) <= 45:
        traits.add("charge_cost_le_45")
    if any(float(x["power"]) >= 90 for x in charges):
        traits.add("charge_power_ge_90")
    if any(float(x["power"]) >= 90 and float(x["energy"]) <= 45 for x in charges):
        traits.add("high_power_charge_le_45_energy")
    if len(charges) == 2:
        cheaper, costlier = sorted(
            charges, key=lambda move: (float(move["energy"]), move["moveId"]))
        # A genuine bait/nuke geometry requires the *costlier* move to be
        # more powerful. The old max(power)>=80 test falsely marked pairs
        # where a cheap 100-power Wild Charge was paired with a weaker,
        # more expensive Thunderbolt as "bait + nuke".
        if (float(costlier["energy"]) - float(cheaper["energy"]) >= 10
                and float(costlier["power"]) >= 80
                and float(costlier["power"]) > float(cheaper["power"])):
            traits.add("bait_nuke_energy_gap_10")
    own_types = set(species_row["types"])
    if fast["type"] in own_types:
        traits.add("fast_move_stab")
    if any(x["type"] in own_types for x in charges):
        traits.add("charged_move_stab")
    if len(attack_types) >= 3:
        traits.add("three_plus_attack_types")
    if len(attack_types) == 1:
        traits.add("only_one_attack_type")
    if len(charges) == 2 and charges[0]["type"] != charges[1]["type"]:
        traits.add("two_charged_types")
    for move in charges:
        traits.update(_effect_traits(move))
    equipped = (fast_id, *charged_ids)
    if any(x in p.get("eliteMoves", ()) for x in equipped):
        traits.add("elite_source_move")
    if any(x in p.get("legacyMoves", ()) for x in equipped):
        traits.add("legacy_source_move")
    if any(catalog.moves[mid].get("damageMethod") or
           catalog.moves[mid].get("isMegaMove") for mid in equipped):
        traits.add("nonordinary_move")
    if coverage_cache is not None:
        coverage = coverage_cache.get(attack_types)
    else:
        coverage = None
    if coverage is None:
        coverage = _coverage_metrics(attack_types)
        if coverage_cache is not None:
            coverage_cache[attack_types] = coverage
    if coverage["neutral_or_better_type_profile_fraction"] >= .9:
        traits.add("neutral_against_90pct_type_profiles")
    if coverage["all_attacks_resisted_type_profile_fraction"] >= .25:
        traits.add("walled_by_25pct_type_profiles")
    return {
        "species_id": p["speciesId"], "fast_move": fast_id,
        "charged_moves": list(charged_ids),
        "charged_slots": len(charged_ids),
        "key": "|".join((p["speciesId"], fast_id, *charged_ids)),
        "traits": sorted(traits),
        "metrics": {
            "fast_turns": turns,
            "fast_energy_per_turn": round(energy / turns, 5),
            "fast_base_damage_per_turn": round(power / turns, 5),
            "first_charge_turns": min(first_turns) if first_turns else None,
            "charged_move_first_turns": {
                x: (t if first_turns else None) for x, t in zip(charged_ids, first_turns or [None] * len(charged_ids))},
            "charged_move_energy": {
                x: catalog.moves[x]["energy"] for x in charged_ids},
            "attack_types": list(attack_types),
            **coverage,
        },
        "mechanics_coverage": (
            "special_review_required" if "nonordinary_move" in traits or
            "needs_mechanics_review" in species_row["traits"]
            else "ordinary_source_move_geometry_only"),
        "source_moves_are_not_confirmed_currently_accessible": True,
    }


def _validated_query(query: dict) -> dict:
    allowed = {"mode", "species_id", "fast_move", "contains_charged_moves",
               "charged_slots", "require_species_traits", "exclude_species_traits",
               "require_loadout_traits", "exclude_loadout_traits",
               "limit", "cursor", "expected_source_sha256", "expected_query_sha256",
               "max_missing_species_traits", "max_missing_loadout_traits",
               "max_evaluated_loadouts"}
    if type(query) is not dict or set(query) - allowed:
        raise ValueError("Unknown search query fields")
    mode = query.get("mode", "loadout")
    if mode not in ("species", "loadout"):
        raise ValueError("Mode must be species or loadout")
    for field in ("species_id", "fast_move", "cursor", "expected_source_sha256", "expected_query_sha256"):
        if field in query and (type(query[field]) is not str or not query[field]):
            raise ValueError("Search identifiers/cursors must be nonempty strings")
    if type(query.get("limit", 30)) is not int or not 1 <= query.get("limit", 30) <= 200:
        raise ValueError("limit must be integer 1..200")
    if "charged_slots" in query and (type(query["charged_slots"]) is not int or
                                     query["charged_slots"] not in (1, 2)):
        raise ValueError("charged_slots must be 1 or 2")
    if (type(query.get("max_evaluated_loadouts", 10000)) is not int or
            not 1 <= query.get("max_evaluated_loadouts", 10000) <= 100000):
        raise ValueError("max_evaluated_loadouts must be integer 1..100000")
    for field in ("require_species_traits", "exclude_species_traits",
                  "require_loadout_traits", "exclude_loadout_traits"):
        values = query.get(field, [])
        if type(values) is not list or any(type(x) is not str for x in values):
            raise ValueError("Trait selectors must be JSON arrays of exact trait IDs")
        if len(values) != len(set(values)):
            raise ValueError("Duplicate trait selector")
        expected_scope = "species" if "species" in field else "loadout"
        for name in values:
            if name not in TRAITS or TRAITS[name].scope != expected_scope:
                raise ValueError("Unknown or wrong-scope factual trait: " + name)
    for field, required in (("max_missing_species_traits", "require_species_traits"),
                            ("max_missing_loadout_traits", "require_loadout_traits")):
        if field in query:
            n = query[field]
            if type(n) is not int or n < 0 or n > len(query.get(required, [])):
                raise ValueError("Missing-trait allowance must be a number within required trait count")
    moves = query.get("contains_charged_moves", [])
    if type(moves) is not list or len(moves) > 2 or any(
            type(x) is not str or not x for x in moves) or len(set(moves)) != len(moves):
        raise ValueError("contains_charged_moves requires 0..2 distinct source IDs")
    if mode == "species" and any(field in query for field in
        ("fast_move", "contains_charged_moves", "charged_slots",
         "require_loadout_traits", "exclude_loadout_traits",
         "max_missing_loadout_traits", "max_evaluated_loadouts")):
        raise ValueError("Cannot search loadout constraints in species mode")
    return query


def search_traits(catalog: Catalog, request: dict) -> dict:
    """Lexically paged factual facets; a page never claims to be exhaustive."""
    request = _validated_query(request)
    source_hash = _source_hash(catalog)
    if "cursor" in request and not (request.get("expected_source_sha256")
                                    and request.get("expected_query_sha256")):
        raise ValueError("Cursor paging requires source and query fingerprints")
    if ("expected_source_sha256" in request and
            request["expected_source_sha256"] != source_hash):
        raise ValueError("Pinned source changed; refuse stale cursor/trait search")
    query_key = {
        "mode": request.get("mode", "loadout"),
        "species_id": request.get("species_id"),
        "fast_move": request.get("fast_move"),
        "contains_charged_moves": sorted(request.get("contains_charged_moves", [])),
        "charged_slots": request.get("charged_slots"),
        "require_species_traits": sorted(request.get("require_species_traits", [])),
        "exclude_species_traits": sorted(request.get("exclude_species_traits", [])),
        "require_loadout_traits": sorted(request.get("require_loadout_traits", [])),
        "exclude_loadout_traits": sorted(request.get("exclude_loadout_traits", [])),
        "max_missing_species_traits": request.get("max_missing_species_traits", 0),
        "max_missing_loadout_traits": request.get("max_missing_loadout_traits", 0),
    }
    query_hash = sha256(json.dumps(query_key, sort_keys=True,
                        separators=(",", ":")).encode("utf-8")).hexdigest()
    if ("expected_query_sha256" in request and
            request["expected_query_sha256"] != query_hash):
        raise ValueError("Trait query changed between cursor pages")
    mode = request.get("mode", "loadout")
    n = request.get("limit", 30)
    max_evaluated = request.get("max_evaluated_loadouts", 10000)
    cursor = request.get("cursor")
    required_s = set(request.get("require_species_traits", ()))
    excluded_s = set(request.get("exclude_species_traits", ()))
    required_l = set(request.get("require_loadout_traits", ()))
    excluded_l = set(request.get("exclude_loadout_traits", ()))
    max_missing_s = request.get("max_missing_species_traits", 0)
    max_missing_l = request.get("max_missing_loadout_traits", 0)
    chosen_moves = set(request.get("contains_charged_moves", ()))
    cpms = load_reference_cpm()
    results = []
    checked_species = 0
    checked_loadouts = 0
    more = False
    scan_budget_exhausted = False
    last_evaluated_key = None
    cache: dict = {}
    def matches(tags, yes, no, allowed_missing):
        return len(yes - tags) <= allowed_missing and not (no & tags)
    for species_id, p in sorted(catalog.species.items()):
        if request.get("species_id") not in (None, species_id):
            continue
        checked_species += 1
        s = species_traits(catalog, p, cpms)
        if not matches(set(s["traits"]), required_s, excluded_s, max_missing_s):
            continue
        if mode == "species":
            if cursor is not None and species_id <= cursor:
                continue
            if len(results) == n:
                more = True
                break
            s["missing_requested_species_traits"] = sorted(required_s - set(s["traits"]))
            s["matched_requested_species_traits"] = sorted(required_s & set(s["traits"]))
            results.append(s)
            continue
        fasts = sorted(set(p["fastMoves"]))
        charged = sorted(set(p["chargedMoves"]))
        for fast in fasts:
            if request.get("fast_move") not in (None, fast):
                continue
            # Both one- and two-charge variants are retained, even when a
            # specimen would normally want its second charged attack unlocked.
            # Merge two sorted lazy streams instead of first enumerating
            # every single-charge variant and only then every two-charge one.
            # That would violate key ordering and make cursor pages miss movesets.
            singles = ((m,) for m in charged)
            pairs = combinations(charged, 2)
            for cmoves in merge(singles, pairs):
                if request.get("charged_slots") not in (None, len(cmoves)):
                    continue
                if not chosen_moves <= set(cmoves):
                    continue
                key = "|".join((species_id, fast, *cmoves))
                if cursor is not None and key <= cursor:
                    continue
                if checked_loadouts >= max_evaluated:
                    # No claim about how many later candidates meet the trait.
                    # The cursor advances even if none on this page matched.
                    scan_budget_exhausted = True
                    break
                checked_loadouts += 1
                last_evaluated_key = key
                row = loadout_traits(catalog, p, fast, cmoves, s,
                                     coverage_cache=cache)
                if not matches(set(row["traits"]), required_l, excluded_l, max_missing_l):
                    continue
                if len(results) == n:
                    more = True
                    break
                # Explicitly link *species* facets for this precise moveset.
                row["species_traits"] = s["traits"]
                row["source_release_flag"] = s["source_released_flag"]
                row["missing_requested_species_traits"] = sorted(
                    required_s - set(s["traits"]))
                row["matched_requested_species_traits"] = sorted(
                    required_s & set(s["traits"]))
                row["missing_requested_loadout_traits"] = sorted(
                    required_l - set(row["traits"]))
                row["matched_requested_loadout_traits"] = sorted(
                    required_l & set(row["traits"]))
                results.append(row)
            if more or scan_budget_exhausted:
                break
        if more or scan_budget_exhausted:
            break
    return {
        "status": "unranked_factual_trait_search_only",
        "mode": mode,
        "source_timestamp": catalog.raw.get("timestamp"),
        "canonical_source_sha256": source_hash,
        "query_sha256": query_hash,
        "all_source_species_form_entries": len(catalog.species),
        "search_species_inspected_this_page": checked_species,
        "search_loadouts_evaluated_this_page": checked_loadouts,
        "results": results,
        "page_size": len(results),
        "has_more_matching_results": (None if scan_budget_exhausted else more),
        "scan_budget_exhausted": scan_budget_exhausted,
        "max_evaluated_loadouts": max_evaluated if mode == "loadout" else None,
        "next_cursor": (
            last_evaluated_key if scan_budget_exhausted else (
                (results[-1]["species_id"] if mode == "species" else results[-1]["key"])
                if more and results else None)),
        "total_matches_across_all_pages": (
            None if more or scan_budget_exhausted or cursor is not None else len(results)),
        "query_exhausted_on_this_page": not more and not scan_budget_exhausted,
        "strategic_rankings": [],
        "owned_collection_consulted": False,
        "live_legality_independently_verified": False,
        "opponent_meta_distribution_used": False,
        "approximate_missing_trait_allowances": {
            "species": max_missing_s, "loadout": max_missing_l},
        "warning": ("Labels are literal, thresholded source mechanics, NOT viability, "
                    "win-rate predictions or PvPoke rank cutoffs. A species can carry "
                    "different tags for different charged/fast loadouts. Unreleased "
                    "forms are retained. Context-dependent roles remain unassigned."),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Unranked species/loadout trait faceting")
    parser.add_argument("--definitions", action="store_true",
                        help="Emit searchable definitions and deferred contextual traits")
    parser.add_argument("--request",
                        help="Local JSON search query; see docs/TRAIT_TAXONOMY.md")
    args = parser.parse_args(argv)
    if args.definitions == bool(args.request):
        parser.error("Select exactly one of --definitions or --request")
    if args.definitions:
        output = trait_definitions()
    else:
        with open(args.request, encoding="utf-8") as f:
            output = search_traits(Catalog.pinned(), json.load(f))
    print(json.dumps(output, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

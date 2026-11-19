"""Runnable roster-blind full-3v3 experiments, never certified GBL rankings.

Finite small pools are exhausted; large pools are sampled with an explicit seed
and coverage ledger. Every candidate uses the SAME scenario/policy/seed battery.
Unfinished or unsupported trajectories contribute uncertainty, never a win.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
from dataclasses import asdict, dataclass
from itertools import combinations, permutations, product
import json
import os
from concurrent.futures import ProcessPoolExecutor
from math import factorial, fsum, inf, isfinite, nextafter
from pathlib import Path
from random import Random
from tempfile import TemporaryFile

from .catalog import (Catalog, battle_stats, best_legal_level, load_reference_cpm,
                      representative_stats, charged_slot_combinations, slot_count)
from .experiment_cache import (ExperimentCache, cached_battle_result, dependencies, digest,
                               engine_fingerprint, validate_battle_result)
from .team_coaching_contracts import TeamMember, source_species_key, validate_source_team_member
from .trait_index import SPECIAL_STATE_FORMS
from .legality import form_admitted, team_source_legality
from .rulesets import (preflight_own_forms, eligibility_mode, filter_pool, require_released,
                       ruleset_preflight, require_format_forms, require_team_mega_limit,
                       is_mega_form, little_eligible)
from .strategy_space import (battle_charge_moves, charge_masks, describe_commitment, mask_json,
                            strategy_mode)
from .special_adapters import SUPPORTED_ENTRY_FORMS, form_configuration, special_state
from .team_characteristics import describe_team
from .public_knowledge import public_move_options, public_combat_options
from .opponent_moveset_pool import expand_scenarios
from . import best_combo
from research_engine.battle_state_core import Combatant, Move, SpecialMechanicRequired
from research_engine.elapsed_clock import ElapsedClockModel, AnimationTimingModel, animation_timing_report
from research_engine.pinned_pvpoke_scalars import MEGA_BONUS
from research_engine.ordinary_team_battle import Member, SideState, run_battle
from research_engine.scenario_policy_battery import Policy
from research_engine.shield_tree import ShieldTreeConfig


DEFAULT_OWN_POLICIES = ['shield_tree_bank', 'shield_tree_cheap']
OPEN_GREAT_OWN_POLICIES = ['shield_tree_lookahead']
DEFAULT_OPPONENT_POLICIES = ['experienced', 'bait_heavy', 'nuke_heavy']
DEFAULT_STYLE_WEIGHTS = {'experienced': .70, 'bait_heavy': .15, 'nuke_heavy': .15}
DEFAULT_SHIELD_ERRORS = {'own': .05, 'experienced': .05, 'bait_heavy': .15, 'nuke_heavy': .10}

EXPERIMENT_CELL_VERSION = 4
FINALIST_PRUNE_MARGIN = .01

POLICIES = {
    "experienced": Policy("outcome_tree", "charge_lookahead", "throw_ready", "stay", False, "a", "typed_pressure"),
    "bait_heavy": Policy("outcome_tree", "cheap", "throw_ready", "stay", False, "a", "first"),
    "nuke_heavy": Policy("outcome_tree", "nuke_bank", "throw_ready", "stay", False, "a", "first"),
    "shield_tree_lookahead": Policy("outcome_tree", "charge_lookahead", "throw_ready", "stay", False, "a", "typed_pressure"),
    "shield_tree_cheap": Policy("outcome_tree", "cheap", "throw_ready", "stay", False, "a", "first"),
    "shield_tree_expensive": Policy("outcome_tree", "expensive", "throw_ready", "stay", False, "a", "first"),
    "shield_tree_overfarm": Policy("outcome_tree", "expensive", "overfarm_one", "stay", False, "a", "first"),
    "shield_tree_bank": Policy("outcome_tree", "bank_for_coverage", "throw_ready", "stay", False, "a", "typed_pressure"),
    "shield_tree_bank_overfarm": Policy("outcome_tree", "bank_for_coverage", "overfarm_one", "stay", False, "a", "typed_pressure"),
    "shield_tree_pressure": Policy("outcome_tree", "typed_pressure", "throw_ready", "stay", False, "a", "typed_pressure"),
    "shield_tree_pressure_overfarm": Policy("outcome_tree", "typed_pressure", "overfarm_one", "stay", False, "a", "typed_pressure"),
    "shield_tree_matchup": Policy("outcome_tree", "typed_pressure", "throw_ready", "revealed_matchup", False, "a", "revealed_matchup"),
    "shield_tree_matchup_overfarm": Policy("outcome_tree", "typed_pressure", "overfarm_one", "revealed_matchup", False, "a", "revealed_matchup"),
    "shield_tree_disguise_pressure": Policy("outcome_tree", "disguise_pressure", "throw_ready", "revealed_matchup", False, "a", "revealed_matchup"),
    "shield_tree_counterplay": Policy("outcome_tree", "counterplay", "throw_ready", "counterplay", False, "a", "revealed_matchup"),
    "shield_tree_pivot": Policy("outcome_tree", "cheap", "throw_ready", "swap_first", False, "a", "first"),
    "shield_tree_post_charge_pivot": Policy("outcome_tree", "cheap", "throw_ready", "after_charge_first", False, "a", "first"),
    "shield_tree_sacrifice": Policy("outcome_tree", "cheap", "throw_ready", "sacrifice", False, "a", "first"),
    "shield_tree_survival": Policy("outcome_tree", "survival", "throw_ready", "stay", False, "a", "typed_pressure"),
    "shield_tree_survival_pivot": Policy("outcome_tree", "survival", "throw_ready", "after_charge_first", False, "a", "typed_pressure"),
    "shield_tree_catch_guard": Policy("outcome_tree", "catch_guard", "throw_ready", "stay", False, "a", "typed_pressure"),
    "shield_tree_catch_guard_overfarm": Policy("outcome_tree", "catch_guard", "overfarm_one", "stay", False, "a", "typed_pressure"),
    "shield_tree_endgame": Policy("outcome_tree", "public_endgame", "throw_ready", "stay", False, "a", "typed_pressure"),
    "shield_tree_endgame_overfarm": Policy("outcome_tree", "public_endgame", "overfarm_one", "stay", False, "a", "typed_pressure"),
}
_LOADED_ENGINE_SHA256 = engine_fingerprint()


def obj(value, allowed, required=()):
    if type(value) is not dict:
        raise ValueError("A request object is required")
    unknown, missing = set(value) - set(allowed), set(required) - set(value)
    if unknown or missing:
        raise ValueError("Unknown fields: " + ", ".join(sorted(unknown)) +
                         "; missing fields: " + ", ".join(sorted(missing)))
    return value


def check_cancelled(cancelled):
    if cancelled is not None and cancelled():
        raise InterruptedError("Experiment cancelled; completed cells remain reusable")


def text_id(value):
    if type(value) is not str or not value.strip():
        raise ValueError("Nonempty exact identifier required")
    return value


def count(value, lo, hi, name):
    if type(value) is not int or not lo <= value <= hi:
        raise ValueError(f"{name} must be an integer in {lo}..{hi}")
    return value


@dataclass(frozen=True)
class Build:
    species_id: str
    fast_move: str
    charged_moves: tuple[str, ...]
    ivs: tuple[int, int, int] | None = None
    level: float | None = None
    mega_level: int | None = None

    def json(self):
        out = {"species_id": self.species_id, "fast_move": self.fast_move,
               "charged_moves": list(self.charged_moves)}
        if self.ivs is not None:
            out["ivs"] = list(self.ivs)
        if self.level is not None:
            out["level"] = self.level
        if self.mega_level is not None:
            out["mega_level"] = self.mega_level
        return out


def parse_build(catalog, raw):
    obj(raw, {"species_id", "fast_move", "charged_moves", "ivs", "level", "mega_level"},
        {"species_id", "fast_move", "charged_moves"})
    charges = raw["charged_moves"]
    if type(charges) is not list or not 1 <= len(charges) <= 2:
        raise ValueError("One or two exact source charged moves required")
    member = TeamMember(text_id(raw["species_id"]), text_id(raw["fast_move"]),
                        tuple(text_id(x) for x in charges))
    validate_source_team_member(catalog, member)
    spread = raw.get("ivs")
    if "ivs" in raw and (type(spread) is not list or len(spread) != 3 or
                        any(type(n) is not int or not 0 <= n <= 15 for n in spread)):
        raise ValueError("Explicit IVs must be three integers in 0..15")
    level = raw.get("level")
    if "level" in raw:
        if (spread is None or type(level) not in (int, float) or not isfinite(level) or
                not 1 <= level <= 51 or level * 2 != int(level * 2)):
            raise ValueError("Explicit level requires IVs and a finite half-level in 1..51")
    mega_level = raw.get("mega_level")
    is_mega = 'mega' in catalog.species[member.species_id].get('tags', ())
    if mega_level is not None:
        if not is_mega or type(mega_level) is not int or mega_level not in (1, 2, 3, 4):
            raise ValueError("mega_level must be 1..4 for an exact Mega form")
        if mega_level == 4 and ('supermega' not in catalog.species[member.species_id].get('tags', ()) or
                                len(catalog.species[member.species_id].get('extraChargedMoves', ())) != 1):
            raise ValueError("Super Max level requires one source-confirmed Mega+ attack")
    return Build(member.species_id, member.fast_move, tuple(sorted(member.charged_moves)),
                 tuple(spread) if spread is not None else None, float(level) if level is not None else None,
                 mega_level)


def species_key(catalog, build):
    return source_species_key(catalog, build.species_id)


def parse_team(catalog, raw):
    if type(raw) is not list or len(raw) != 3:
        raise ValueError("Three explicit lead-first team builds required")
    team = tuple(parse_build(catalog, row) for row in raw)
    if len({species_key(catalog, b) for b in team}) != 3:
        raise ValueError("Duplicate Pokedex species, including alternate/shadow forms")
    if sum(b.level is not None and b.level > 50 for b in team) > 1:
        raise ValueError('At most one explicitly boosted >level-50 buddy per team')
    require_team_mega_limit(catalog, team, context='Team')
    return team


def team_json(team):
    return [b.json() for b in team]


def _reference_stats(pokemon, cpms, cap_key, cache):
    if cache is None:
        return representative_stats(pokemon, cpms, cap_key)
    # Scoped to one source-pool call. Include mutable source fields so even a
    # caller callback cannot reuse a specimen after changing its facts.
    reference = pokemon.get('defaultIVs', {}).get(cap_key)
    if not isinstance(reference, list) or len(reference) != 4:
        return representative_stats(pokemon, cpms, cap_key)
    key = (pokemon['speciesId'], tuple(sorted(pokemon['baseStats'].items())),
           cap_key, repr(reference))
    if key not in cache:
        cache[key] = representative_stats(pokemon, cpms, cap_key)
    return cache[key]


def modeled_member(catalog, build, cpms, *, ruleset=None, _reference_cache=None):
    ruleset = ruleset or ruleset_preflight({'format_id': 'great-hypothesis'}, catalog=catalog)
    cp_cap = ruleset['cp_cap']
    require_format_forms(catalog, [build.species_id], ruleset, context='Battle member')
    p = catalog.species[build.species_id]
    validate_source_team_member(catalog, TeamMember(build.species_id, build.fast_move, build.charged_moves))
    state = special_state(catalog, build.species_id)
    is_mega = 'mega' in p.get('tags', ())
    if is_mega and not ruleset.get('mega_forms_supported'):
        raise SpecialMechanicRequired("Mega forms require an explicit Mega ruleset")
    if build.mega_level is not None and (
            not is_mega or type(build.mega_level) is not int or build.mega_level not in (1, 2, 3, 4)):
        raise ValueError("mega_level must be 1..4 on a Mega form")
    copy_entry = (build.species_id == 'smeargle' and p.get('maximumChargedSlots') == 1
                  and bool(p.get('copyAcquisition')))
    if state is None and not copy_entry and (build.species_id in SPECIAL_STATE_FORMS or p.get("formChange") or
            (p.get("extraChargedMoves") and not is_mega_form(p)) or
            p.get("nativeStatBuffs")):
        raise SpecialMechanicRequired("Special form requires independently verified state adapter")
    if build.level is not None and build.ivs is None:
        raise ValueError("An explicit level requires explicit IVs")
    super_max = is_mega and build.mega_level == 4
    if super_max and ('supermega' not in p.get('tags', ()) or len(p.get('extraChargedMoves', ())) != 1):
        raise SpecialMechanicRequired("Super Max extra move is unverified in the source")
    # Niantic excludes the Super Max CP bonus from Master League. The extra
    # Charged Attack's Mega Level multiplier still applies independently.
    bonus = 2 if super_max and ruleset['league'] != 'master' else 0
    if build.level is not None:
        # Mega-specific temporary CP reduction in capped Mega leagues: retain
        # the owner's level/IVs as the input specimen, and use the highest
        # *effective* half-level at or below the CP cap in battle. Niantic has
        # announced downscaling but not a complete public stat conversion;
        # this is explicitly a level-equivalent modeling hypothesis.
        effective_level = build.level + bonus
        natural = battle_stats(p, build.ivs, effective_level, cpms)
        stats = (best_legal_level(p, build.ivs, cpms, cp_cap=cp_cap,
                                  max_level=effective_level)
                 if is_mega_form(p) and ruleset['mega_allowed'] and
                    cp_cap is not None and natural.cp > cp_cap else natural)
    else:
        stats = (battle_stats(p, build.ivs or (15, 15, 15), 50 + bonus, cpms) if cp_cap is None else
                 best_legal_level(p, build.ivs, cpms, cp_cap=cp_cap) if build.ivs is not None else
                 _reference_stats(p, cpms, f'cp{cp_cap}', _reference_cache))
        # A missing/invalid reference is not evidence that every obtainable
        # build is impossible. For tradeable forms keep a deterministic low-IV
        # traded profile if the published one violates its own source floor/cap.
        # Do not invent zero-IV research/mythical specimens to make them fit.
        if (build.ivs is None and cp_cap is not None and
                'untradeable' not in p.get('tags', ()) and
                (stats.cp > cp_cap or stats.level < p.get('levelFloor', 1))):
            stats = best_legal_level(p, (1, 1, 1), cpms, cp_cap=cp_cap)
    if (stats is None or cp_cap is not None and stats.cp > cp_cap or stats.level > ruleset['maximum_level'] + bonus or
            stats.level < p.get("levelFloor", 1)):
        raise SpecialMechanicRequired(f"No valid CP-cap {cp_cap}, <=level-{ruleset['maximum_level']} build")
    fighter = Combatant(build.species_id, tuple(p["types"]), stats.attack,
                        stats.defense, stats.hp, stats.hp,
                        shadow="shadow" in p.get("tags", ()))
    fast = Move.from_gm(catalog.moves[build.fast_move])
    form_options = form_configuration(catalog, build.species_id, stats, cpms, cp_cap)
    if 'aegislash_stats' in form_options:
        form_options['blade_fast'] = Move.from_gm(catalog.moves[build.fast_move.removeprefix('AEGISLASH_CHARGE_')])
    if 'minior_stats' in form_options:
        profile = form_options['minior_stats']
        from dataclasses import replace
        fighter = replace(fighter, attack=profile.meteor_attack, defense=profile.meteor_defense)
    charged = tuple(Move.from_gm(catalog.moves[m]) for m in build.charged_moves)
    # Niantic grants these source-listed third attacks at every Mega level;
    # Mega Level 4 increases the added attack's power by 30 percent.
    mega_extra = is_mega and bool(p.get('extraChargedMoves'))
    multiplier = None
    if mega_extra:
        if 'supermega' not in p.get('tags', ()) or len(p['extraChargedMoves']) != 1:
            raise SpecialMechanicRequired("Mega extra attack requires a reviewed source declaration")
        mega_move = Move.from_gm(catalog.moves[p['extraChargedMoves'][0]])
        if not mega_move.is_mega_move or not mega_move.is_charged or mega_move.damage_method:
            raise SpecialMechanicRequired("Unverified Mega extra attack mechanics")
        # PvPoke DamageCalculator.MEGA_BONUS[level - 1], not binary64 1.1/1.2/1.3.
        # The pinned source's automatic Mega reference is Level 3.
        resolved_mega_level = build.mega_level if build.mega_level is not None else 3
        multiplier = MEGA_BONUS[resolved_mega_level - 1]
        charged += (mega_move,)
    if not fast.is_fast or any(not m.is_charged for m in charged):
        raise SpecialMechanicRequired("Selected source slots have no ordinary fast/charged energy route")
    dark_wheel = (Move.from_gm(catalog.moves['AURA_WHEEL_DARK'])
                  if build.species_id == 'morpeko_full_belly' else None)
    return Member(fighter, fast, charged, special_state=state, aura_wheel_dark=dark_wheel,
                  mega_third_enabled=mega_extra, mega_move_multiplier=multiplier, **form_options)


def make_side(catalog, team, cpms, *, ruleset=None):
    if sum('mega' in catalog.species[b.species_id].get('tags', ()) for b in team) > 1:
        raise SpecialMechanicRequired("Only one Mega may participate on a team")
    return SideState(tuple(modeled_member(catalog, b, cpms, ruleset=ruleset) for b in team))


def source_pool(catalog, species=None, *, cancelled=None, eligibility="source_released", ruleset=None):
    """Count every source loadout, reporting explicit model exclusions separately."""
    eligibility_mode({"eligibility_mode": eligibility})
    ruleset = ruleset or ruleset_preflight({'format_id': 'great-hypothesis'}, catalog=catalog)
    ids = sorted(catalog.species) if species is None else species
    if (type(ids) is not list or not ids or
            any(type(s) is not str or s not in catalog.species for s in ids) or len(set(ids)) != len(ids)):
        raise ValueError("candidate_species must contain distinct exact source forms")
    cpms = load_reference_cpm()
    groups = defaultdict(list)
    reference_cache = {}
    census = []
    for sid in ids:
        check_cancelled(cancelled)
        p = catalog.species[sid]
        ncharges = len(set(p["chargedMoves"]))
        supermax_source = (
            'mega' in p.get('tags', ()) and ruleset.get('mega_forms_supported') and
            'supermega' in p.get('tags', ()) and len(p.get('extraChargedMoves', ())) == 1)
        total = (slot_count(p)
                 * (2 if ruleset["league"] == "master" else 1) * (4 if supermax_source else 1))
        supported = []
        errors = Counter()
        # Avoid materializing Smeargle's enormous pool simply to reject its route.
        admitted, release_reason = form_admitted(p, eligibility)
        if not admitted:
            errors[release_reason] = total
        elif ruleset['league'] == 'little' and not little_eligible(p):
            errors['outside_little_evolution_rules'] = total
        elif is_mega_form(p) and not ruleset['mega_allowed']:
            errors['mega_not_allowed_by_ruleset'] = total
        elif ruleset['allowed_types'] is not None and not set(p['types']).intersection(ruleset['allowed_types']):
            errors['outside_cup_type_restriction'] = total
        elif sid not in SUPPORTED_ENTRY_FORMS and not (sid == 'smeargle' and p.get('copyAcquisition')) and (sid in SPECIAL_STATE_FORMS or p.get("formChange") or
                (p.get("extraChargedMoves") and not is_mega_form(p)) or p.get("nativeStatBuffs")):
            errors["special_state_adapter_unverified"] = total
        else:
            for fast in sorted(set(p["fastMoves"])):
                charges = sorted(set(p["chargedMoves"]))
                for pair in charged_slot_combinations(p):
                    check_cancelled(cancelled)
                    # None retains the historical reference Level 3 identity.
                    # All accepted extra-attack strengths must also be generated;
                    # otherwise an exhausted pool silently omits Levels 1 and 2.
                    levels = (1, 2, None, 4) if supermax_source else (None,)
                    profiles = [Build(sid, fast, pair, mega_level=mega) for mega in levels]
                    if ruleset['league'] == 'master':
                        profiles.extend(Build(sid, fast, pair, (15, 15, 15), 51.0, mega)
                                        for mega in levels)
                    for build in profiles:
                        try:
                            modeled_member(catalog, build, cpms, ruleset=ruleset, _reference_cache=reference_cache)
                        except (ValueError, SpecialMechanicRequired) as exc:
                            errors[str(exc)] += 1
                        else:
                            supported.append(build)
        groups[p.get("dex", sid)].extend(supported)
        census.append({"species_id": sid, "source_loadouts": total,
                       "modelable_loadouts": len(supported), "exceptions": dict(errors),
                       "source_released_flag": p.get("released"),
                       **({"mega_profile_coverage": {
                           "generated_levels": [1, 2, 3, 4], "reference_level": 3,
                           "reference_level_encoding": "omitted_mega_level",
                           "modelable_levels": sorted({b.mega_level or 3 for b in supported}),
                       }} if supermax_source else {})})
    return dict((k, v) for k, v in groups.items() if v), census


def exact_build_pool(catalog, raw, species=None, *, cancelled=None, ruleset=None):
    """Declared equipment/stat profiles; never expand them into source variants."""
    if type(raw) is not list or not 1 <= len(raw) <= 5000:
        raise ValueError("candidate_builds must contain 1..5000 distinct exact source builds")
    if species is not None and (type(species) is not list or not species or
            any(type(s) is not str or s not in catalog.species for s in species) or len(set(species)) != len(species)):
        raise ValueError("candidate_species must contain distinct exact source forms")
    groups, seen, counts = defaultdict(list), set(), Counter()
    cpms = load_reference_cpm()
    for row in raw:
        check_cancelled(cancelled)
        build = parse_build(catalog, row)
        if build in seen or species is not None and build.species_id not in species:
            raise ValueError("candidate_builds must be distinct and within candidate_species when supplied")
        try:
            modeled_member(catalog, build, cpms, ruleset=ruleset)
        except SpecialMechanicRequired as exc:
            raise ValueError("Unsupported exact candidate build: " + str(exc)) from exc
        seen.add(build)
        groups[species_key(catalog, build)].append(build)
        counts[build.species_id] += 1
    census = [{"species_id": sid, "source_loadouts": n, "modelable_loadouts": n,
               "exceptions": {}, "source_released_flag": catalog.species[sid].get("released"),
               "census_basis": "declared_exact_stat_and_equipment_profiles_only"}
              for sid, n in sorted(counts.items())]
    return dict(groups), census


def _elementary(weights, degree):
    values = [1] + [0] * degree
    for weight in weights:
        for k in range(degree, 0, -1):
            values[k] += values[k - 1] * weight
    return values[degree]


def form_coverage(catalog, teams, census, *, anchors=(), previous_forms=()):
    """Report represented forms separately from source inventory and team-space coverage."""
    modeled = {row["species_id"] for row in census if row["modelable_loadouts"]}
    viable = {row["species_id"] for row in census
              if row.get("viable_modelable_loadouts", row["modelable_loadouts"])}
    anchored = {row["species_id"] for row in anchors}
    anchor_dexes = {catalog.species[sid].get("dex", sid) for sid in anchored}
    excluded = {sid for sid in modeled if sid not in anchored and
                catalog.species[sid].get("dex", sid) in anchor_dexes}
    eligible = (viable - excluded) | anchored
    excluded_by_full_core = modeled - anchored if len(anchored) == 3 else set()
    if len(anchored) == 3:
        eligible = anchored
    represented = {member.species_id for team in teams for member in team}
    cumulative = represented | set(previous_forms)
    return {"eligible_modelable_forms": len(eligible), "represented_forms": len(eligible & represented),
            "represented_form_ids": sorted(represented),
            "unrepresented_form_ids": sorted(eligible - represented),
            "excluded_by_anchored_species_clause": sorted(excluded),
            "excluded_by_full_core": sorted(excluded_by_full_core),
            "all_eligible_forms_represented": not (eligible - represented),
            "cumulative_represented_forms": len(eligible & cumulative),
            "cumulative_represented_form_ids": sorted(cumulative),
            "cumulative_unrepresented_form_ids": sorted(eligible - cumulative),
            "all_eligible_forms_represented_cumulatively": not (eligible - cumulative),
            "all_teams_moves_IVs_exhausted": False,
            "note": "Representation means a form appears in candidate teams, not that all its partners, moves, orders, IVs or strategies were searched. Model/source eligibility is not live cup legality."}


def search_candidates(catalog, request, *, cancelled=None, prepared_pool=None, previous_forms=(),
                      trio_options=None, initial_teams=None):
    """Exhaust small spaces; reproducibly explore larger ones without rank pruning."""
    limit = count(request.get("max_candidates", 12), 1, 200, "max_candidates")
    seed = count(request.get("search_seed", 0), 0, 2**31 - 1, "search_seed")
    sampling = request.get("sampling", "random")
    if sampling not in ("random", "balanced"):
        raise ValueError("sampling must be random or balanced")
    prior = request.get("prior_forms", [])
    if (type(prior) is not list or any(type(sid) is not str or sid not in catalog.species for sid in prior)
            or len(set(prior)) != len(prior)):
        raise ValueError("prior_forms must contain distinct exact source form IDs")
    previous_forms = (*prior, *previous_forms)
    release_mode = eligibility_mode(request)
    ruleset = ruleset_preflight({'format_id': 'great-hypothesis', **request}, catalog=catalog)
    joint = best_combo.enabled({"mode": "search", **request})
    if joint and ruleset["ruleset_id"] != "ordinary_great_1500_v1":
        raise ValueError("best_combo uses the ordinary Great League equipment pin")
    anchors = request.get("anchors", [])
    if type(anchors) is not list or len(anchors) > 3:
        raise ValueError("anchors must be an array with at most three members")
    for anchor in anchors:
        if type(anchor) is not dict or type(anchor.get("species_id")) is not str or anchor["species_id"] not in catalog.species:
            raise ValueError("Anchor requires an exact source species/form")
    require_released(catalog, [a["species_id"] for a in anchors], release_mode, context="Anchor")
    groups, census = (exact_build_pool(catalog, request["candidate_builds"], request.get("candidate_species"), cancelled=cancelled, ruleset=ruleset)
                      if "candidate_builds" in request else prepared_pool if prepared_pool is not None else
                      source_pool(catalog, request.get("candidate_species"), cancelled=cancelled, eligibility=release_mode, ruleset=ruleset))
    groups, census = filter_pool(catalog, (groups, census), release_mode, ruleset)
    fixed = {}
    anchor_choices = []
    anchor_dex = []
    cpms = load_reference_cpm()
    for row in anchors:
        obj(row, {"species_id", "fast_move", "charged_moves", "ivs", "level", "mega_level", "slot", "lock_moves"}, {"species_id"})
        if type(row.get("lock_moves", False)) is not bool:
            raise ValueError("lock_moves must be an explicit boolean")
        if "level" in row and "ivs" not in row:
            raise ValueError("Explicit level requires IVs")
        sid = text_id(row["species_id"])
        if sid in catalog.species:
            require_released(catalog, [sid], release_mode, context="Anchor")
        if sid not in catalog.species:
            raise ValueError("Unknown anchored species: " + sid)
        dex = catalog.species[sid].get("dex", sid)
        if dex in anchor_dex:
            raise ValueError("Duplicate anchored Pokedex species")
        anchor_dex.append(dex)
        if sid not in {c["species_id"] for c in census}:
            raise ValueError("An anchor is outside candidate_species")
        if row.get("lock_moves") is True or ({"fast_move", "charged_moves"} <= set(row) and
                                               ("ivs" in row or "level" in row or "mega_level" in row)):
            if not {"fast_move", "charged_moves"} <= set(row):
                raise ValueError("Locked move anchors require an exact moveset")
            build = parse_build(catalog, {k: v for k, v in row.items() if k not in {"slot", "lock_moves"}})
            modeled_member(catalog, build, cpms, ruleset=ruleset)
            options = ([b for b in groups.get(dex, ()) if b.species_id == sid and
                        b.fast_move == build.fast_move and b.charged_moves == build.charged_moves and
                        ("ivs" not in row or b.ivs == build.ivs) and
                        ("level" not in row or b.level == build.level) and
                         ("mega_level" not in row or b.mega_level == build.mega_level)]
                       if "candidate_builds" in request else [build])
        else:
            charges = row.get("charged_moves", [])
            if (type(charges) is not list or len(charges) > 2 or
                    any(type(x) is not str for x in charges) or len(set(charges)) != len(charges)):
                raise ValueError("Anchored charged moves must be an array of up to two distinct IDs")
            options = [b for b in groups.get(dex, ()) if b.species_id == sid and
                       (row.get("fast_move") is None or b.fast_move == row["fast_move"]) and
                       set(charges) <= set(b.charged_moves)]
            if "ivs" in row or "level" in row or "mega_level" in row:
                # Preserve a specimen independently of its move choice. Every
                # generated equipment variant passes the ordinary build/stat
                # validation, including exact-pool and cap constraints.
                exact_options = []
                for option in options:
                    build = parse_build(catalog, {**option.json(),
                        **{k: row[k] for k in ("ivs", "level", "mega_level") if k in row}})
                    if "candidate_builds" in request and build != option:
                        continue
                    modeled_member(catalog, build, cpms, ruleset=ruleset)
                    exact_options.append(build)
                options = exact_options
        if not options:
            raise ValueError("Anchor has no modeled source loadout: " + sid)
        index = len(anchor_choices)
        anchor_choices.append(options)
        if "slot" in row:
            slot = count(row["slot"], 0, 2, "anchor slot")
            if slot in fixed:
                raise ValueError("Duplicate fixed anchor position")
            fixed[slot] = index
    others = {k: v for k, v in groups.items() if k not in anchor_dex}
    kits = {}
    if joint:
        from .opponent_moveset_pool import load_rankings
        rankings = load_rankings()
        exact_pool = "candidate_builds" in request

        def representatives(options, anchor):
            grouped = defaultdict(list)
            for build in options:
                grouped[best_combo.specimen(build)].append(build)
            reps = []
            for key, builds in sorted(grouped.items()):
                check_cancelled(cancelled)
                # Explicit exact-build pools and exact equipment anchors
                # already define the allowed kits.
                allowed = (builds if exact_pool or len(builds) == 1 and
                           {"fast_move", "charged_moves"} <= anchor.keys()
                           else best_combo.member_kits(catalog, builds, rankings.get(key[0]), anchor))
                if allowed:
                    kits[key] = tuple(sorted(set(allowed), key=best_combo.kit_key))
                    reps.append(kits[key][0])
            return reps

        anchor_choices = [representatives(options, anchor)
                          for options, anchor in zip(anchor_choices, anchors)]
        others = {dex: reps for dex, options in others.items()
                  if (reps := representatives(options, {}))}
        viable_counts = Counter()
        for key, options in kits.items():
            viable_counts[key[0]] += len(options)
        census = [{**row, "viable_modelable_loadouts": viable_counts[row["species_id"]]} for row in census]
    missing = 3 - len(anchor_choices)
    # Count *legal* team selections before deciding exhaustive vs bounded search.
    # A party has at most one boosted buddy AND at most one Mega. Both constraints
    # apply independently; an explicitly level-51 Mega uses one slot of each.
    def profile_counts(options):
        counts = Counter()
        for build in options:
            counts[(int(build.level is not None and build.level > 50),
                    int(is_mega_form(catalog.species[build.species_id])))] += 1
        return counts

    def combine_profiles(left, right):
        result = Counter()
        for (buddy_a, mega_a), left_count in left.items():
            for (buddy_b, mega_b), right_count in right.items():
                if buddy_a + buddy_b <= 1 and mega_a + mega_b <= 1:
                    result[(buddy_a + buddy_b, mega_a + mega_b)] += left_count * right_count
        return result

    anchors_profile = Counter({(0, 0): 1})
    for options in anchor_choices:
        anchors_profile = combine_profiles(anchors_profile, profile_counts(options))
    dp = [Counter() for _ in range(missing + 1)]
    dp[0][(0, 0)] = 1
    for options in others.values():
        profiles = profile_counts(options)
        for n in range(missing, 0, -1):
            dp[n].update(combine_profiles(dp[n-1], profiles))
    space = (1 if joint else factorial(3-len(fixed))) * sum(
        anchor_count * other_count
        for (buddy_a, mega_a), anchor_count in anchors_profile.items()
        for (buddy_b, mega_b), other_count in dp[missing].items()
        if buddy_a + buddy_b <= 1 and mega_a + mega_b <= 1
    )
    if not space:
        raise ValueError("At least three distinct modelable species satisfying the Mega/buddy limits are needed")
    def order_teams(chosen):
        if (sum(b.level is not None and b.level > 50 for b in chosen) > 1 or
                sum(is_mega_form(catalog.species[b.species_id]) for b in chosen) > 1):
            return
        free = [i for i in range(3) if i not in fixed]
        for perm in permutations([chosen[i] for i in range(len(chosen)) if i not in fixed.values()]):
            team = [None] * 3
            for slot, idx in fixed.items():
                team[slot] = chosen[idx]
            for slot, member in zip(free, perm):
                team[slot] = member
            yield tuple(team)
    candidates = []
    seeds = {}
    if initial_teams is not None:
        if not joint or type(initial_teams) is not list or not 1 <= len(initial_teams) <= min(20, limit):
            raise ValueError("initial_teams requires 1..min(20,max_candidates) exact best-combo teams")
        fixed_forms = {slot: anchors[idx]["species_id"] for slot, idx in fixed.items()}
        for raw in initial_teams:
            team = parse_team(catalog, raw)
            key = best_combo.trio_key(team)
            if (any(b not in kits.get(best_combo.specimen(b), ()) for b in team) or
                    not set(anchor_dex) <= {species_key(catalog, b) for b in team} or
                    any(team[slot].species_id != sid for slot, sid in fixed_forms.items())):
                raise ValueError("initial_teams must satisfy the declared viable equipment, pool and anchors")
            if team in seeds.setdefault(key, set()):
                raise ValueError("initial_teams must be distinct")
            seeds[key].add(team)
    if space <= limit:
        for chosen_anchors in product(*anchor_choices):
            for dexes in combinations(others, missing):
                for extra in product(*(others[k] for k in dexes)):
                    ordered = order_teams((*chosen_anchors, *extra))
                    if joint:
                        first = next(ordered, None)
                        if first is not None:
                            candidates.append(first)
                    else:
                        candidates.extend(ordered)
        method = "exhaustive_within_declared_modelable_pool"
    else:
        rng, seen = Random(seed), set(seeds)
        if joint:
            candidates.extend(min(seeds[key], key=lambda team: tuple(
                (best_combo.specimen(b), best_combo.kit_key(b)) for b in team)) for key in sorted(seeds))
        by_form = defaultdict(list)
        for options in others.values():
            for build in options:
                by_form[build.species_id].append(build)
        exposure = Counter(previous_forms)
        if joint:
            exposure.update(b.species_id for team in candidates for b in team)
        # Species-balanced sampling keeps rare/off-meta species eligible without
        # million-moveset Smeargle pools dominating the draw. It is not a meta prior.
        for _ in range(limit * 100):
            if len(candidates) == limit:
                break
            check_cancelled(cancelled)
            chosen = tuple(rng.choice(v) for v in anchor_choices)
            if sampling == "balanced":
                # Never insist on a second unseen Mega when the only
                # remaining zero-exposure forms are Mega forms. Filter by
                # team resource feasibility BEFORE selecting least exposed
                # source forms, then permit previously exposed partners.
                used = set(anchor_dex)
                extra = []
                mega_used = sum('mega' in catalog.species[b.species_id].get('tags', ())
                                for b in chosen)
                buddy_used = sum(b.level is not None and b.level > 50 for b in chosen)
                for _ in range(missing):
                    eligible = {}
                    for sid, builds in by_form.items():
                        if catalog.species[sid].get('dex', sid) in used:
                            continue
                        legal = [b for b in builds
                                 if mega_used + ('mega' in catalog.species[b.species_id].get('tags', ())) <= 1
                                 and buddy_used + (b.level is not None and b.level > 50) <= 1]
                        if legal:
                            eligible[sid] = legal
                    if not eligible:
                        break
                    minimum = min(exposure[sid] for sid in eligible)
                    sid = rng.choice([sid for sid in eligible if exposure[sid] == minimum])
                    build = rng.choice(eligible[sid])
                    extra.append(build)
                    used.add(catalog.species[sid].get('dex', sid))
                    mega_used += 'mega' in catalog.species[build.species_id].get('tags', ())
                    buddy_used += build.level is not None and build.level > 50
                if len(extra) != missing:
                    continue
                chosen += tuple(extra)
            else:
                dexes = rng.sample(list(others), missing)
                chosen += tuple(rng.choice(others[k]) for k in dexes)
            ordered = list(order_teams(chosen))
            if not ordered:
                continue
            team = ordered[0] if joint else rng.choice(ordered)
            identity = best_combo.trio_key(team) if joint else team
            if identity not in seen:
                seen.add(identity)
                candidates.append(team)
                exposure.update(member.species_id for member in team)
            if len(candidates) == limit:
                break
        method = ("seeded_least_represented_form_sample_no_popularity_filter" if sampling == "balanced"
                  else "seeded_species_balanced_sample_no_popularity_or_roster_filter")
    if joint:
        candidates.sort(key=best_combo.trio_key)
        fixed_forms = {slot: anchors[idx]["species_id"] for slot, idx in fixed.items()}
        if trio_options is not None:
            trio_options.update(trios=[best_combo.Trio(team, kits, fixed_forms) for team in candidates],
                                seeds=seeds)
    return candidates, {
        "method": method, "search_seed": seed, "eligibility_mode": release_mode,
        "candidate_pool_basis": "declared_exact_stat_and_equipment_profiles" if "candidate_builds" in request else "source_loadouts",
        "declared_source_forms": len(census), "all_pinned_source_forms": len(catalog.species),
        "source_loadouts_in_declared_pool": sum(r["source_loadouts"] for r in census),
        ("modelable_species_stat_trios" if joint else "modelable_ordered_team_hypotheses"): space,
        "evaluated_candidate_teams": len(candidates),
        "exhaustive_in_declared_modelable_pool": len(candidates) == space,
        "exhaustive_in_all_source_forms": False,
        "census": census,
        "iv_assumption": "published_source_reference_or_feasible_traded_fallback_except_explicit_IV_anchors",
        "no_claim_of_all_IV_or_special_form_search": True,
        "sampling": sampling, "form_coverage": form_coverage(catalog, candidates, census, anchors=anchors, previous_forms=previous_forms),
    }


def review_candidates(catalog, request, *, cancelled=None, replacement_groups=None):
    check_cancelled(cancelled)
    team = parse_team(catalog, request["team"])
    release_mode = eligibility_mode(request)
    ruleset = ruleset_preflight({'format_id': 'great-hypothesis', **request}, catalog=catalog)
    require_released(catalog, [b.species_id for b in team], release_mode, context="Submitted team")
    limit = count(request.get("max_candidates", 12), 1, 200, "max_candidates")
    locks = request.get("locked_slots", [])
    if type(locks) is not list or any(type(s) is not int for s in locks) or len(set(locks)) != len(locks):
        raise ValueError("locked_slots must be an array of distinct positions")
    for slot in locks:
        count(slot, 0, 2, "locked slot")
    candidates, edits = [team], {digest(team_json(team)): {"kind": "original"}}
    alternatives = request.get("alternatives")
    if alternatives is not None:
        if type(alternatives) is not list or len(alternatives) > 199:
            raise ValueError("alternatives must be an array of at most 199 exact teams")
        proposals = [(parse_team(catalog, x), "explicit_alternative") for x in alternatives]
        require_released(catalog, [b.species_id for t, _ in proposals for b in t], release_mode, context="Alternatives")
    else:
        proposals = [(p, "team_order") for p in permutations(team) if p != team]
        for slot, b in enumerate(team):
            p = catalog.species[b.species_id]
            for fast in sorted(set(p["fastMoves"])):
                if fast != b.fast_move:
                    new = list(team)
                    new[slot] = Build(b.species_id, fast, b.charged_moves, b.ivs, b.level, b.mega_level)
                    proposals.append((tuple(new), "fast_move"))
            for index in range(len(b.charged_moves)):
                for move in sorted(set(p["chargedMoves"]) - set(b.charged_moves)):
                    charges = list(b.charged_moves)
                    charges[index] = move
                    new = list(team)
                    new[slot] = Build(b.species_id, b.fast_move, tuple(sorted(charges)), b.ivs, b.level, b.mega_level)
                    proposals.append((tuple(new), "charged_move"))
            if len(b.charged_moves) == 1:
                for move in sorted(set(p["chargedMoves"]) - set(b.charged_moves)):
                    new = list(team)
                    new[slot] = Build(b.species_id, b.fast_move, tuple(sorted((*b.charged_moves, move))), b.ivs, b.level, b.mega_level)
                    proposals.append((tuple(new), "charged_slot_add"))
        if "candidate_species" in request:
            groups = (replacement_groups if replacement_groups is not None else
                      source_pool(catalog, request["candidate_species"], cancelled=cancelled, eligibility=release_mode, ruleset=ruleset)[0])
            groups = filter_pool(catalog, (groups, []), release_mode, ruleset)[0]
            for slot in range(3):
                for choices in groups.values():
                    for build in choices:
                        check_cancelled(cancelled)
                        if build.species_id == team[slot].species_id:
                            continue
                        if species_key(catalog, build) in {species_key(catalog, b) for i, b in enumerate(team) if i != slot}:
                            continue
                        new = list(team)
                        new[slot] = build
                        proposals.append((tuple(new), "species_replacement"))
    available = []
    seen = {team}
    for candidate, kind in proposals:
        check_cancelled(cancelled)
        if (sum(b.level is not None and b.level > 50 for b in candidate) > 1 or
                sum(is_mega_form(catalog.species[b.species_id]) for b in candidate) > 1):
            continue
        if candidate in seen or any(candidate[s] != team[s] for s in locks):
            continue
        seen.add(candidate)
        available.append((candidate, kind))
    # Round-robin edit kinds prevents the budget being consumed by positions alone.
    groups = defaultdict(list)
    for candidate, kind in available:
        groups[kind].append(candidate)
    rng = Random(count(request.get("search_seed", 0), 0, 2**31 - 1, "search_seed"))
    for values in groups.values():
        rng.shuffle(values)
    while len(candidates) < limit and any(groups.values()):
        for kind in sorted(groups):
            if groups[kind] and len(candidates) < limit:
                candidate = groups[kind].pop()
                candidates.append(candidate)
                edits[digest(team_json(candidate))] = {"kind": kind}
    return candidates, {"method": "paired_submitted_team_review",
                        "original_team_preserved": True,
                        "declared_edit_hypotheses": len(available),
                        "evaluated_candidate_teams": len(candidates),
                        "exhaustive_in_declared_edit_pool": len(candidates) == len(available) + 1,
                        "edits": edits}


def parse_scenarios(catalog, raw, *, limit=30):
    if type(raw) is not list or not 1 <= len(raw) <= limit:
        raise ValueError(f"Provide 1..{limit} complete explicit opponent scenarios")
    scenarios, ids = [], set()
    for row in raw:
        obj(row, {"id", "team", "weight", "basis", "source_ref", "source", "evidence"}, {"id", "team", "basis"})
        sid = text_id(row["id"])
        if sid in ids:
            raise ValueError("Duplicate scenario ID")
        ids.add(sid)
        if type(row["basis"]) is not str or row["basis"] not in {"hypothesis", "adversarial", "observed_complete_team"}:
            raise ValueError("Scenario basis must be explicit")
        if row["basis"] == "observed_complete_team":
            text_id(row.get("source_ref"))
        weight = row.get("weight", 1)
        if type(weight) not in (int, float) or not isfinite(weight) or not 0 < weight <= 1e6:
            raise ValueError("Positive finite scenario weight required")
        if "source_ref" in row:
            text_id(row["source_ref"])
        scenarios.append((sid, parse_team(catalog, row["team"]), weight, row["basis"]))
    return scenarios


def parse_request_scenarios(catalog, request):
    from .verified_meta import WEIGHTED_MAX_SCENARIOS
    limit = WEIGHTED_MAX_SCENARIOS if request.get('opponent_source') == 'weighted_evidence' else 30
    return parse_scenarios(catalog, request['scenarios'], limit=limit)


def battle_budget(request):
    if best_combo.enabled(request):
        value = request.get("max_battles")
        if "max_battles" in request and (type(value) is not int or value < 1):
            raise ValueError("max_battles must be a positive integer")
        return value
    ceiling = 2_000_000 if request.get('opponent_source') == 'weighted_evidence' else 100_000
    return count(request.get("max_battles", 5000), 1, ceiling, "max_battles")


def policy_names(value):
    if (type(value) is not list or not 1 <= len(value) <= len(POLICIES) or
            any(type(x) is not str or x not in POLICIES for x in value) or len(set(value)) != len(value)):
        raise ValueError("Choose distinct named non-oracle research policies")
    return value


def own_policy_names(request):
    default = (OPEN_GREAT_OWN_POLICIES if request['format_id'] == 'great'
               and request['mode'] == 'search' else DEFAULT_OWN_POLICIES)
    return policy_names(request.get('own_policies', default))


def battle_cell(catalog, own, opponent, pa, pb, seed, tie, cap, cpms, *,
                execution_profile=None, execution_seed=0, charge_allowlists=None,
                charge_phases=None, ruleset=None, elapsed_clock_model=None, animation_timing_model=None,
                shield_tree=None, shield_error_rates=None, opponent_ruleset=None):
    from dataclasses import replace
    if charge_allowlists is not None and charge_phases is not None:
        raise ValueError('charge allowlists and shield-phase commitments cannot be combined')
    try:
        a = make_side(catalog, own, cpms, ruleset=ruleset)
        b = make_side(catalog, opponent, cpms, ruleset=opponent_ruleset or ruleset)
        knowledge = None
        if any(POLICIES[p].charge in {'public_endgame', 'survival'} for p in (pa, pb)):
            knowledge = {}
            for species_id in {build.species_id for build in (*own, *opponent)}:
                options = public_move_options(catalog, species_id)
                if options is not None:
                    knowledge[species_id] = options
        combat_knowledge = None
        if any(POLICIES[p].charge == 'survival' or POLICIES[p].shield == 'outcome_tree' for p in (pa, pb)):
            effective_rules = ruleset or ruleset_preflight({'format_id': 'great-hypothesis'}, catalog=catalog)
            combat_knowledge = {}
            for species_id in {build.species_id for build in (*own, *opponent)}:
                options = public_combat_options(catalog, species_id, cpms, effective_rules)
                if options is not None:
                    combat_knowledge[species_id] = options
        tree_config = ShieldTreeConfig(**(shield_tree or {"max_depth": 1}))
        rates = {**DEFAULT_SHIELD_ERRORS, **(shield_error_rates or {})}
        tree_config = replace(tree_config, shield_error_rate_a=rates['own'],
                              shield_error_rate_b=rates.get(pb, 0),
                              thrower_model_b=pb if pb in DEFAULT_STYLE_WEIGHTS else None)
        trace = run_battle(a, b, replace(POLICIES[pa], cmp_tie=tie), POLICIES[pb],
                           chance_seed=seed, max_turns=cap, execution_a=execution_profile,
                           execution_seed_a=execution_seed, charge_allowlists_a=charge_allowlists,
                           charge_phases_a=charge_phases, public_moves=knowledge,
                           public_combat=combat_knowledge, fresh_battle=True,
                           elapsed_clock_model=elapsed_clock_model, animation_timing_model=animation_timing_model,
                           shield_tree_config=tree_config)
    except SpecialMechanicRequired as exc:
        return {"status": "unsupported", "reason": str(exc), "utility": None,
                "events": [], "eligible_for_strategic_ranking": False}
    utility = (1 if trace.winner == "a" else 0 if trace.winner == "b"
               else .5 if trace.reason == "faint" else None)
    return {"status": "resolved" if utility is not None else "incomplete",
            "reason": trace.reason, "winner": trace.winner, "utility": utility,
            "turns": trace.turns, "events": list(trace.events),
            "remaining_hp": {"a": [m.combatant.hp for m in trace.a.members],
                             "b": [m.combatant.hp for m in trace.b.members]},
            "eligible_for_strategic_ranking": trace.eligible_for_strategic_ranking}


@dataclass
class _PreparedCombo:
    team: tuple
    team_id: str
    masks: tuple
    full_mask: tuple
    cells: list
    strategy_indexes: dict
    pilot_jobs: list
    remaining_jobs: list


def _accurate_bounds(cells):
    cells = list(cells)
    total = fsum(c["weight"] for c in cells)
    if not total:
        return [0., 1.]
    return [fsum(c["weight"] * (c["result"]["utility"] if c["result"] is not None and
                              c["result"]["utility"] is not None else edge) for c in cells) / total
            for edge in (0, 1)]


def _bounds(cells):
    total = sum(c["weight"] for c in cells)
    return [sum(c["weight"] * (c["result"]["utility"] if c["result"]["utility"] is not None else edge)
                for c in cells) / total for edge in (0, 1)]


def opponent_weights(names, raw=None):
    """Strictly positive sensitivity weights, normalized over the declared set."""
    raw = ({name: DEFAULT_STYLE_WEIGHTS.get(name, 1) for name in names} if raw is None else raw)
    if type(raw) is not dict or set(raw) != set(names):
        raise ValueError('opponent_policy_weights must name every declared opponent policy exactly')
    if any(type(w) not in (int, float) or not isfinite(w) or w <= 0 for w in raw.values()):
        raise ValueError('opponent_policy_weights must be positive finite numbers')
    total = sum(raw.values())
    if not isfinite(total):
        raise ValueError('opponent_policy_weights total must be finite')
    return {name: raw[name] / total for name in names}


def shield_errors(raw=None):
    raw = {} if raw is None else raw
    obj(raw, {'own', *POLICIES})
    if any(type(w) not in (int, float) or not isfinite(w) or not 0 <= w <= 1 for w in raw.values()):
        raise ValueError('shield_error_rates must be finite fractions')
    return {**DEFAULT_SHIELD_ERRORS, **raw}


def win_bounds(cells):
    total = sum(c['weight'] for c in cells)
    lower = sum(c['weight'] for c in cells if c['result'].get('winner') == 'a') / total
    unknown = sum(c['weight'] for c in cells if c['result']['utility'] is None) / total
    return [lower, lower + unknown]


def parse_shield_tree(raw=None):
    raw = {} if raw is None else raw
    obj(raw, {"max_depth", "thrower_model", "epsilon", "charge_lookahead_turns"})
    return asdict(ShieldTreeConfig(**{"max_depth": 1, **raw}))


_WORKER_CATALOG = _WORKER_CPMS = None


def _init_battle_worker(catalog, cpms):
    global _WORKER_CATALOG, _WORKER_CPMS
    _WORKER_CATALOG, _WORKER_CPMS = catalog, cpms


def _battle_worker(task):
    args, kwargs = task
    return battle_cell(_WORKER_CATALOG, *args, _WORKER_CPMS, **kwargs)


def experiment_request(catalog, request, *, cache=None, progress=None, cancelled=None, prepared_pool=None,
                       screening=None, best_combo_regrade=False):
    """Evaluate uncached cells in processes; parent alone owns cache and ordering."""
    catalog = Catalog.snapshot(catalog)
    request = deepcopy(request)
    workers = request.get('workers', os.environ.get('COUNTERCURRENT_WORKERS', os.cpu_count() or 1))
    if type(workers) is str and workers.isdecimal():
        workers = int(workers)
    workers = count(workers, 1, 256, 'workers')
    # Pool startup is lazy: failed preflight and entirely cached runs spawn none.
    with ProcessPoolExecutor(max_workers=workers, initializer=_init_battle_worker,
                             initargs=(catalog, load_reference_cpm())) as executor:
        return _experiment_request(catalog, request, cache=cache, progress=progress,
                                   cancelled=cancelled, prepared_pool=prepared_pool,
                                   executor=executor if workers > 1 else None, workers=workers,
                                   screening=screening, best_combo_regrade=best_combo_regrade)


def _experiment_request(catalog, request, *, cache=None, progress=None, cancelled=None,
                        prepared_pool=None, executor=None, workers=1, screening=None,
                        best_combo_regrade=False):
    """Run an auditable finite experimental comparison. No roster or human prior."""
    if engine_fingerprint() != _LOADED_ENGINE_SHA256:
        raise ValueError("Engine files changed after import; restart Python before running experiments")
    catalog = Catalog.snapshot(catalog)
    request = deepcopy(request)
    from .verified_meta import resolve_opponents, scenario_rulesets
    request, verified_meta = resolve_opponents(catalog, request)
    obj(request, {"mode", "format_id", "cp_cap", "team", "alternatives", "anchors", "locked_slots",
                  "candidate_species", "candidate_builds", "max_candidates", "search_seed", "scenarios", "own_policies",
                  "opponent_policies", "seeds", "max_turns", "max_battles", "sampling", "prior_forms", "ruleset_id", "eligibility_mode", "charge_strategy_mode", "charge_allowlists", "charge_phases", "elapsed_clock_model", "animation_timing_model", "shield_tree", "workers", "opponent_policy_weights", "shield_error_rates", "opponent_moveset_pool", "opponent_source", "owner_cup_weights", "best_combo", "leaderboard_size", "initial_teams", "best_combo_pruning"},
        {"mode", "format_id", "scenarios"})
    shield_tree = parse_shield_tree(request.get("shield_tree"))
    ruleset = ruleset_preflight(request, catalog=catalog)
    preflight_own_forms(catalog, request)
    charge_mode = strategy_mode(request)
    raw_elapsed = request.get("elapsed_clock_model")
    elapsed_clock_model = None
    if raw_elapsed is not None:
        obj(raw_elapsed, {"extra_ms_per_charge", "evidence_basis", "source_id"},
            {"extra_ms_per_charge"})
        elapsed_clock_model = ElapsedClockModel(**raw_elapsed)
    raw_animation = request.get("animation_timing_model")
    animation_timing_model = None
    if raw_animation is not None:
        obj(raw_animation, {"charged_duration_ms", "form_change_duration_ms"}, set())
        animation_timing_model = AnimationTimingModel(**raw_animation)
        if elapsed_clock_model is not None:
            raise ValueError("Measured sensitivity and the legacy synthetic override cannot be combined")
    if type(request["mode"]) is not str or request["mode"] not in {"search", "review"}:
        raise ValueError("mode must be search or review")
    if request["mode"] == "search" and any(k in request for k in ("team", "alternatives", "locked_slots")):
        raise ValueError("Open/anchored search cannot take a submitted team")
    if request["mode"] == "review" and ("team" not in request or "anchors" in request):
        raise ValueError("Review requires a team; use locked_slots to preserve exact members")
    if request["mode"] == "review" and any(field in request for field in ("sampling", "prior_forms")):
        raise ValueError("sampling and prior_forms apply only to open/anchored search")
    if request["mode"] != "search" and "candidate_builds" in request:
        raise ValueError("candidate_builds applies only to single-pass experiment search mode")
    scenarios = parse_request_scenarios(catalog, request)
    opponent_rules = scenario_rulesets(catalog, verified_meta, ruleset)
    if opponent_rules:
        if ruleset['ruleset_id'] != 'ordinary_great_1500_v1':
            raise ValueError('Weighted evidence requires ordinary Great League for the candidate')
        for sid, team, *_ in scenarios:
            require_format_forms(catalog, [b.species_id for b in team], opponent_rules[sid],
                                 context=f'Weighted opponent {sid}')
    else:
        require_format_forms(catalog, [b.species_id for _, t, *_ in scenarios for b in t],
                             ruleset, context='Opponent scenarios')
    require_released(catalog, [b.species_id for _, t, *_ in scenarios for b in t], ruleset["eligibility_mode"], context="Opponent scenarios")
    scenarios, moveset_pool = expand_scenarios(catalog, scenarios, request.get('opponent_moveset_pool'),
                                              preselected=bool(opponent_rules))
    pool_identity = ({k: v for k, v in moveset_pool.items() if k != 'variants'}
                     if opponent_rules else moveset_pool)
    if moveset_pool['enabled'] and (ruleset['cp_cap'] != 1500 or ruleset['mega_allowed']):
        raise ValueError('Pinned opponent moveset pool supports ordinary Great League only')
    own_policies = own_policy_names(request)
    opponent_policies = policy_names(request.get("opponent_policies", DEFAULT_OPPONENT_POLICIES))
    weights = opponent_weights(opponent_policies, request.get('opponent_policy_weights'))
    errors = shield_errors(request.get('shield_error_rates'))
    seeds = request.get("seeds", [0, 1])
    if (type(seeds) is not list or not 1 <= len(seeds) <= 20 or
            any(type(s) is not int for s in seeds) or len(set(seeds)) != len(seeds)):
        raise ValueError("seeds must be an array of 1..20 distinct integers")
    for seed in seeds:
        count(seed, 0, 2**31 - 1, "chance seed")
    cap = count(request.get("max_turns", 900), 1, 1800, "max_turns")
    budget = None if best_combo_regrade else battle_budget(request)
    joint = best_combo.enabled(request)
    if joint and screening is not None:
        raise ValueError("Exact-team screening is incompatible with best_combo")
    if not joint and {"leaderboard_size", "initial_teams", "best_combo_pruning"} & request.keys():
        raise ValueError("leaderboard_size, initial_teams and best_combo_pruning require best_combo")
    leaderboard_size = count(request.get("leaderboard_size", best_combo.DEFAULT_LEADERBOARD_SIZE),
                             1, 200, "leaderboard_size")
    combo_pruning = request.get("best_combo_pruning", True)
    if type(combo_pruning) is not bool:
        raise ValueError("best_combo_pruning must be boolean")
    if "initial_teams" in request and request["initial_teams"] is None:
        raise ValueError("initial_teams must contain exact best-combo teams")
    trio_options = {}
    candidates, coverage = (search_candidates(catalog, request, cancelled=cancelled, prepared_pool=prepared_pool,
                                              trio_options=trio_options, initial_teams=request.get("initial_teams"))
                            if request["mode"] == "search" else review_candidates(catalog, request, cancelled=cancelled))

    def commitments(team):
        full = battle_charge_moves(catalog, team, ruleset=ruleset)
        masks = charge_masks(team, charge_mode, request.get("charge_allowlists"), equipped=full,
                             fixed_phases=request.get("charge_phases"))
        return masks, full

    if joint:
        trios = trio_options["trios"]
        combinations_planned = sum(trio.combinations for trio in trios)
        strategy_count = sum(trio.commitments(
            charge_mode, lambda b: battle_charge_moves(catalog, (b,), ruleset=ruleset)[0])
            for trio in trios)
    else:
        team_commitments = [commitments(team) for team in candidates]
        strategy_count = sum(len(masks) for masks, _ in team_commitments)
    estimated = strategy_count * len(scenarios) * len(own_policies) * len(opponent_policies) * len(seeds) * 2
    if budget is not None and estimated > budget:
        raise ValueError(f"Battery requires {estimated} cells, exceeding max_battles={budget}; raise max_battles or reduce the declared scope")
    deps = dependencies(catalog)
    cpms = load_reference_cpm()
    scenario_total = sum(s[2] for s in scenarios)
    cells_per_scenario = len(own_policies) * len(opponent_policies) * len(seeds) * 2
    all_cells, rows = [], []
    done = 0
    record_labels = (charge_mode in ("all_subsets", "shield_phases") or
                     "charge_allowlists" in request or "charge_phases" in request)
    def prepare(team, masks, full_mask, *, screen, restored=None):
        nonlocal done
        cells = []
        team_key = digest(team_json(team))
        strategy_indexes = defaultdict(list)
        jobs = []
        for (sid, opponent, weight, basis), pa, pb, seed, tie, mask in product(
                scenarios, own_policies, opponent_policies, seeds, ("a", "b"), masks):
            check_cancelled(cancelled)
            described = describe_commitment(mask, full_mask)
            opposing_rules = opponent_rules.get(moveset_pool['variants'][sid]['original_scenario_id'])
            key_data = {"cell_version": EXPERIMENT_CELL_VERSION, "dependencies": deps, "own": team_json(team), "opponent": team_json(opponent),
                        "pa": pa, "pb": pb, "seed": seed, "tie": tie, "cap": cap,
                        "shield_tree": shield_tree, "opponent_policy_weights": weights, "shield_error_rates": errors, "opponent_moveset_pool": pool_identity,
                        'ruleset_id': ruleset['ruleset_id'],
                        **({'opponent_ruleset_id': opposing_rules['ruleset_id']} if opposing_rules else {}),
                        **({'elapsed_clock_model': asdict(elapsed_clock_model)}
                           if elapsed_clock_model is not None else {}),
                        **({'animation_timing_model': asdict(animation_timing_model)}
                           if animation_timing_model is not None else {}),
                        **described["cache"]}
            key = digest(key_data)
            # Best-combo screens inspect only logically scheduled cells.
            # A warm cache must not give a trio a tighter ranking cutoff.
            result = (restored[len(cells)] if restored is not None else
                      None if joint else cached_battle_result(cache, key, max_turns=cap))
            if result is not None:
                if restored is None:
                    done += 1
                    if progress is not None:
                        progress(done, estimated)
            else:
                jobs.append((cells, len(cells), key, (
                    (team, opponent, pa, pb, seed, tie, cap),
                    dict(ruleset=ruleset, opponent_ruleset=opposing_rules, elapsed_clock_model=elapsed_clock_model,
                         animation_timing_model=animation_timing_model,
                         shield_tree=shield_tree, shield_error_rates=errors, **described["kwargs"]))))
            if screen:
                strategy_indexes[pa, mask].append(len(cells))
            cells.append({"scenario_id": sid, "own_policy": pa, "opponent_policy": pb,
                          "seed": seed, "cmp_tie": tie, "weight": weight / scenario_total / cells_per_scenario * len(opponent_policies) * weights[pb],
                          "moveset_variant": moveset_pool["variants"][sid]["kind"],
                          "original_scenario_id": moveset_pool["variants"][sid]["original_scenario_id"],
                          "result": result, **(described["label"] if record_labels else {})})
        pilot_jobs, remaining_jobs = [], []
        pilot_indexes = set()
        if screen:
            for indexes in strategy_indexes.values():
                order = sorted(indexes, key=lambda i: -cells[i]["weight"])
                pilot_indexes.update(order[:len(order) // 2])
        for job in jobs:
            (pilot_jobs if job[1] in pilot_indexes else remaining_jobs).append(job)
        return _PreparedCombo(team, team_key, masks, full_mask, cells, strategy_indexes,
                              pilot_jobs, remaining_jobs)

    completed = {}

    def resolve(jobs):
        nonlocal done
        # The queue spans teams and uses bounded worker submissions. Equivalent
        # cells can share a native trajectory even without a persistent cache.
        batch_size = workers * 16
        for start in range(0, len(jobs), batch_size):
            chunk = jobs[start:start+batch_size]
            distinct = {key: task for _, _, key, task in chunk if key not in completed}
            if joint and cache is not None:
                for key in list(distinct):
                    result = cached_battle_result(cache, key, max_turns=cap)
                    if result is not None:
                        completed[key] = result
                        del distinct[key]
            tasks = distinct.values()
            evaluated = (executor.map(_battle_worker, tasks) if executor is not None else
                         (battle_cell(catalog, *args, cpms, **kwargs) for args, kwargs in tasks))
            fresh = dict(zip(distinct, evaluated))
            for cells, index, key, _ in chunk:
                check_cancelled(cancelled)
                if key not in completed:
                    result = fresh[key]
                    validate_battle_result(result, max_turns=cap)
                    if cache is not None:
                        cache.put(key, result)
                    completed[key] = result
                cells[index]["result"] = completed[key]
                done += 1
                if progress is not None:
                    progress(done, estimated)

    def pilot(line):
        resolve(line.pilot_jobs)
        line.pilot_jobs.clear()
        return screen_bound(line)

    def screen_bound(line):
        # Use identical weights for pilot and full batteries. A missing result
        # and an inconclusive trajectory both get the maximum cell utility.
        upper = max(_accurate_bounds(line.cells[i] for i in indexes)[1]
                    for indexes in line.strategy_indexes.values())
        scored = sum(c['result'] is not None for c in line.cells)
        return dict(team_id=line.team_id, team=team_json(line.team),
                    optimistic_bound=min(1., nextafter(upper, inf)),
                    full_accuracy_cells=scored, remaining_cells=len(line.cells) - scored)

    def finish(line):
        resolve(line.pilot_jobs)
        resolve(line.remaining_jobs)

    bounds_of = _accurate_bounds if joint or best_combo_regrade else _bounds

    def score(line):
        team, masks, full_mask, cells = line.team, line.masks, line.full_mask, line.cells
        strategy_rows = []
        for pa, mask in product(own_policies, masks):
            described = describe_commitment(mask, full_mask)
            if record_labels:
                indexes = [i for i, c in enumerate(cells) if c["own_policy"] == pa and
                           all(c.get(key) == value for key, value in described["label"].items())]
            else:
                indexes = [i for i, c in enumerate(cells) if c["own_policy"] == pa]
            chosen = [cells[i] for i in indexes]
            adversarial = {pb: bounds_of([c for c in chosen if c["opponent_policy"] == pb])
                           for pb in opponent_policies}
            strategy_rows.append({"strategy_id": digest({"policy": pa, **described["identity"]}),
                                  "policy": pa, **described["identity"],
                                  "cell_indexes": indexes,
                                  "battery_utility_bounds": bounds_of(chosen),
                                  "opponent_policy_bounds": adversarial,
                                  "worst_opponent_policy_lower_bound": min(b[0] for b in adversarial.values())})
        def strategy_objective(row):
            # A phase split is reported only when its tested bounds are better.
            # All-subsets rows are static, so the extra key does not reorder them.
            contingent = "charge_phases" in row
            if contingent:
                width = sum(len(set(slot["shielded"]) | set(slot["open"])) for slot in row["charge_phases"])
            else:
                width = sum(map(len, row["charge_allowlists"]))
            return (row["battery_utility_bounds"][0], row["battery_utility_bounds"][1],
                    0 if contingent else 1, width, row["policy"], row["strategy_id"])
        selected = max(strategy_rows, key=strategy_objective)
        policies, fixed_policies = {}, {}
        fields = ("battery_utility_bounds", "opponent_policy_bounds", "worst_opponent_policy_lower_bound")
        for pa in own_policies:
            best_for_policy = max((r for r in strategy_rows if r["policy"] == pa), key=strategy_objective)
            policies[pa] = {k: best_for_policy[k] for k in fields}
            if "charge_phases" in best_for_policy:
                policies[pa]["charge_phases"] = best_for_policy["charge_phases"]
            elif charge_mode == "all_subsets":
                policies[pa]["charge_allowlists"] = best_for_policy["charge_allowlists"]
            elif charge_mode == "shield_phases":
                policies[pa]["charge_allowlists"] = best_for_policy["charge_allowlists"]
            full_row = next((r for r in strategy_rows if r["policy"] == pa and
                             r.get("charge_allowlists") == mask_json(full_mask) and "charge_phases" not in r), None)
            if full_row:
                fixed_policies[pa] = {k: full_row[k] for k in fields}
        best = selected["policy"]
        best_cells = [cells[i] for i in selected["cell_indexes"]]
        by_scenario = defaultdict(list)
        for cell in best_cells:
            by_scenario[cell["scenario_id"]].append(cell)
        bounds = bounds_of(best_cells)
        failures = [c for c in best_cells if c["result"]["utility"] == 0]
        identifier = digest(team_json(team))
        row = {"team_id": identifier, "team": team_json(team),
                     "best_tested_policy": best, "policy_results": policies,
                     "cells": cells,
                     "battery_utility_bounds": bounds,
                     "weighted_win_rate_bounds": win_bounds(best_cells),
                     "moveset_pool_win_rate_bounds": {kind: win_bounds([c for c in best_cells if c['moveset_variant'] == kind])
                                                       for kind in ('meta', 'niche')
                                                       if any(c['moveset_variant'] == kind for c in best_cells)},
                     "per_style_win_rate_bounds": {pb: win_bounds([c for c in best_cells if c['opponent_policy'] == pb])
                                                   for pb in opponent_policies},
                     "robust_tested_policy_lower_bound": policies[best]["worst_opponent_policy_lower_bound"],
                     "resolved_cells": sum(c["result"]["status"] == "resolved" for c in cells),
                     "total_cells": len(cells),
                     "unresolved_reasons": dict(Counter(c["result"]["reason"] for c in cells
                                                        if c["result"]["status"] != "resolved")),
                     "scenario_bounds": {sid: bounds_of(by_scenario[sid]) for sid, *_ in scenarios},
                     "playbook": {"policy": asdict(POLICIES[best]), "status": "research_policy_description",
                                  "human_execution_quality_verified": False},
                     "failure_examples": failures[:2],
                     "eligible_for_strategic_ranking": False}
        if joint or best_combo_regrade:
            row["full_battery_optimistic_bound"] = max(r["battery_utility_bounds"][1] for r in strategy_rows)
        if full_mask != tuple(b.charged_moves for b in team):
            row['battle_charged_moves'] = mask_json(full_mask)
        if record_labels:
            recorded = {"best_tested_strategy_id": selected["strategy_id"], "strategy_results": strategy_rows,
                        "full_equipment_policy_results": fixed_policies}
            if "charge_phases" in selected:
                recorded["best_tested_charge_phases"] = selected["charge_phases"]
                row["playbook"]["charge_phases"] = selected["charge_phases"]
            else:
                recorded["best_tested_charge_allowlists"] = selected["charge_allowlists"]
                row["playbook"]["charge_allowlists"] = selected["charge_allowlists"]
            row.update(recorded)
            if charge_mode == "shield_phases":
                static_rows = [r for r in strategy_rows if "charge_phases" not in r]
                if static_rows:
                    best_static = max(static_rows, key=strategy_objective)
                    row["shield_phase_objective_not_worse_than_static"] = (
                        strategy_objective(selected)[:2] >= strategy_objective(best_static)[:2])
        if charge_mode == "all_subsets":
            full_cells = [c for c in cells if c.get("charge_allowlists") == mask_json(full_mask)]
        elif charge_mode == "shield_phases":
            full_label = describe_commitment(tuple((moves, moves) for moves in full_mask), full_mask)["label"]
            full_cells = [c for c in cells if all(c.get(key) == value for key, value in full_label.items())]
        else:
            full_cells = cells
        return row, full_cells

    def add_team_details(row, team):
        row["team_characteristics"] = describe_team(catalog, team, ruleset)
        row["source_legality"] = team_source_legality(catalog, team, ruleset["eligibility_mode"])
    dropped = []
    combo_comparison = None
    if joint:
        def prepare_combo(team, *, restored=None):
            check_cancelled(cancelled)
            completed.clear()  # Only the current configuration needs trajectory deduplication.
            return prepare(team, *commitments(team), screen=combo_pruning, restored=restored)

        with TemporaryFile() as scratch:
            rows, combo_comparison = best_combo.evaluate_trios(
                trios, prepare=prepare_combo, pilot=pilot, finish=finish,
                score=lambda line: score(line)[0], leaderboard_size=leaderboard_size,
                margin=FINALIST_PRUNE_MARGIN, prune=combo_pruning, seeds=trio_options["seeds"],
                scratch=scratch)
        for row in rows:
            add_team_details(row, parse_team(catalog, row["team"]))
        combo_comparison.update(leaderboard_size=leaderboard_size, safe_margin=FINALIST_PRUNE_MARGIN,
                                planned_combinations=combinations_planned, planned_cells=estimated,
                                candidate_trios=len(trios), pruning_enabled=combo_pruning,
                                viability_cutoff=best_combo.VIABILITY_CUTOFF)
        coverage.update(candidate_unit="exact_form_and_stat_trio",
                        drawn_candidate_trios=len(trios),
                        evaluated_candidate_teams=len(rows),
                        pilot_only_candidate_trios=len(combo_comparison["pruned_trios"]))
        if not rows:
            raise ValueError("No viable modelable candidate trios")
    else:
        batches = [prepare(team, masks, full, screen=team_id in (screening or {}))
                   for team, (masks, full), team_id in
                   zip(candidates, team_commitments, (digest(team_json(team)) for team in candidates))]
        resolve([job for line in batches for job in line.pilot_jobs])
        dropped_ids = set()
        for line in batches:
            cutoff = (screening or {}).get(line.team_id)
            if cutoff is not None:
                bound = screen_bound(line)
                if bound["remaining_cells"] and bound["optimistic_bound"] < cutoff - FINALIST_PRUNE_MARGIN:
                    dropped_ids.add(line.team_id)
                    dropped.append(dict(bound, cutoff_lower_bound=cutoff))
        resolve([job for line in batches if line.team_id not in dropped_ids for job in line.remaining_jobs])
        for line in batches:
            if line.team_id not in dropped_ids:
                row, full_cells = score(line)
                add_team_details(row, line.team)
                rows.append(row)
                all_cells.append(full_cells)

    if request["mode"] == "review" and batches[0].team_id not in dropped_ids:
        baseline = all_cells[0]
        for row, cells in zip(rows, all_cells):
            total = sum(c["weight"] for c in cells)
            paired = []
            for a, b in zip(baseline, cells):
                ua, ub = a["result"]["utility"], b["result"]["utility"]
                paired.append((a["weight"], (ub if ub is not None else 0) - (ua if ua is not None else 1),
                               (ub if ub is not None else 1) - (ua if ua is not None else 0)))
            row["paired_delta_bounds_vs_original_same_policy"] = (
                [0, 0] if row is rows[0] else
                [sum(p[0] * p[i] for p in paired) / total for i in (1, 2)])
            row["edit"] = coverage["edits"][row["team_id"]]
        original_id = rows[0]["team_id"]
    else:
        original_id = None
    rows.sort(key=best_combo.rank_key)
    from .own_search_evidence import annotate_search_evidence
    off_meta_teams = annotate_search_evidence(catalog, rows, ruleset=ruleset, scenarios=scenarios,
                                              weighted_audit=verified_meta if opponent_rules else None,
                                              comparison_rows=combo_comparison["other_tested_results"] if joint else ())
    if dependencies(catalog) != deps:
        raise ValueError("Dependencies changed during the experiment; refusing a mixed-version report")
    return {
        "status": "experimental_full_team_comparison", "format_id": request["format_id"], "ruleset": ruleset,
        "run_id": digest({"request": request, "dependencies": deps}),
        "dependencies": deps, "request": request, "coverage": coverage,
        "original_team_id": original_id, "results": rows,
        "own_moveset_evidence_basis": "all_evaluated_complete_team_contexts_not_individual_move_scores",
        "off_meta_viable_teams": off_meta_teams,
        "battery_cells": done, "workers": workers, "shield_tree": shield_tree, "cache": {"hits": cache.hits, "misses": cache.misses} if cache else None,
        **({"pruning": {"safe_margin": FINALIST_PRUNE_MARGIN, "screened_candidates": sum(line.team_id in screening for line in batches),
                        "dropped": dropped}} if screening is not None else {}),
        **({"best_combo_comparison": combo_comparison} if joint else {}),
        "opponent_policy_weights": weights, "shield_error_rates": errors,
        "opponent_moveset_pool": moveset_pool,
        "verified_meta": verified_meta,
        "opponent_sources": {row['id']: {k: row[k] for k in ('basis', 'source_ref', 'source', 'team', 'weight') if k in row}
                             for row in request['scenarios']},
        "selection_objective": "weighted_battery_utility_bounds_then_deterministic_ties",
        "charge_strategy_mode": charge_mode,
        "contingent_strategy_space_exhausted": False,
        "scenario_weight_basis": ("weighted_evidence_transfer_and_public_sample_counts" if opponent_rules else
                                  "verified_observed_sample_counts_not_population_priors" if verified_meta else
                                  "caller_declared_sensitivity_weights_not_GBL_population_probabilities"),
        "human_behavior_model_used": False,
        "elapsed_clock_model": asdict(elapsed_clock_model) if elapsed_clock_model else None,
        "elapsed_clock_calibrated_to_live_play": False,
        "animation_timing": animation_timing_report(model=animation_timing_model or AnimationTimingModel()),
        "ownership_overlay_loaded": False,
        "live_format_legality_verified": False, "eligible_for_strategic_ranking": False,
        "limits": ["Ordered only by performance in the declared experimental battery, not live GBL strength.",
                   "Utility is win=1, tie=0.5, loss=0; unresolved cells span 0..1. Bounds are not confidence intervals.",
                   "Own policy is selected on this battery; an independent later holdout is required.",
                   "Named policies are sensitivity hypotheses, not calibrated human frequencies.",
                   "All-subsets mode selects one static move-use commitment across the complete battery. Shield-phase mode adds one shielded subset and one open subset per member, still as one battery-wide commitment. Bait counts, catches, farms, endgames and optimal human play remain unsearched. Full-equipment mode preserves fixed-policy behavior.",
                   "Typed-pressure, coverage-banking and revealed-matchup policies remain baselines. Optional catch guards use versioned public HP/reveal history and inferred energy/cooldown ranges for one bounded delay. No calibrated human catch probabilities or full contingent game-tree lookahead.",
                   "Survival policies compare whole coverage waits, ready throws and fast finishes using source-wide public stat/damage bounds, energy, shields, stages, Disguise and possible losing CMP. Forecasts assume the visible opponent stays; unknown facts or computation limits do not certify safety. No hidden opposing build or intent is used.",
                   "Reference IVs and selected scenario moves are explicit assumptions; hidden teams are not inferred.",
                   "Search is bounded; coverage and unsupported forms are reported. No optimality claim.",
                   "2026 real-game trajectory parity remains unverified.",
                    "Elapsed-clock sensitivity uses caller-declared extra Charged Attack duration; no independently verified live animation timing or public-history clock parity.",
                   "Default recommendations use the pinned PvPoke released boolean cited on ruleset.release_manifest. That snapshot is not live Niantic legality, current TM access, or cup certification."],
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description="Reproducible full-team research experiments")
    parser.add_argument("--request", required=True)
    parser.add_argument("--db", default=str(Path.home() / ".cache/countercurrent/experiments.sqlite3"))
    parser.add_argument("--output")
    args = parser.parse_args(argv)
    request = json.loads(Path(args.request).read_text())
    with ExperimentCache(args.db) as cache:
        result = experiment_request(Catalog.pinned(), request, cache=cache)
    rendered = json.dumps(result, indent=2, allow_nan=False)
    if args.output:
        from .today_log import _private_path
        path = _private_path(args.output)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(rendered + "\n", encoding="utf-8")
        path.chmod(0o600)
    else:
        print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

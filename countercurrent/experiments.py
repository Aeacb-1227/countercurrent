"""Runnable roster-blind full-3v3 experiments, never certified GBL rankings.

Finite small pools are exhausted; large pools are sampled with an explicit seed
and coverage ledger. Every candidate uses the SAME scenario/policy/seed battery.
Unfinished or unsupported trajectories contribute uncertainty, never a win.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextvars import ContextVar
from copy import deepcopy
from dataclasses import asdict, dataclass, replace
from functools import lru_cache
from itertools import combinations, permutations, product
import json
from math import factorial, isfinite
from pathlib import Path
from random import Random

from .behavior_range import opponent_behavior_range
from .catalog import (Catalog, battle_stats, best_legal_level, load_reference_cpm,
                      representative_stats, charged_slot_combinations, slot_count)
from .experiment_cache import (ExperimentCache, cached_battle_result, dependencies, digest,
                               engine_fingerprint, validate_battle_result)
from .team_coaching_contracts import TeamMember, source_species_key, validate_source_team_member
from .trait_index import SPECIAL_STATE_FORMS
from .legality import form_admitted, modeled_acquisition_minima, team_source_legality
from .rulesets import (preflight_own_forms, eligibility_mode, filter_pool, require_released,
                       ruleset_preflight, require_format_forms, require_team_mega_limit,
                       is_mega_form, little_eligible)
from .strategy_space import (battle_charge_moves, charge_masks, describe_commitment, mask_json,
                            strategy_mode)
from .special_adapters import SUPPORTED_ENTRY_FORMS, alternate_form_moves, form_specimen, special_state
from .team_characteristics import describe_team
from .public_knowledge import public_move_options, public_combat_options
from research_engine.battle_state_core import Combatant, Move, SpecialMechanicRequired, effect_probability, ordinary_damage
from research_engine.elapsed_clock import ElapsedClockModel
from research_engine.pinned_pvpoke_scalars import MEGA_BONUS
from research_engine.charge_reply import PVPOKE_STYLE_REPLY
from research_engine.ordinary_team_battle import (
    DEFAULT_PLAYER, PVPOKE_STYLE_OPPONENT, Member, PublicRolloutMemberBuilder, SideState,
    public_rollout_stat_state, run_battle,
)
from research_engine.scenario_policy_battery import PUBLIC_ROLLOUT_SWITCHES, Policy


BATTLE_CMP_TIE = DEFAULT_PLAYER.cmp_tie
POLICIES = {
    "whole_battle": DEFAULT_PLAYER,
    # Opt-in voluntary switching: stay or switch by whole-battle-objective
    # rollouts against the public opponent model (public_rollout_switch).
    "public_rollout_switch": Policy("counterplay", "counterplay", "throw_ready", "public_rollout", False, BATTLE_CMP_TIE, "revealed_matchup"),
    "public_rollout_selective": Policy("training", "selective_bait", "training_overfarm", "training_safe", False, BATTLE_CMP_TIE, "revealed_matchup"),
    "public_rollout_switch_reconciled": Policy("counterplay", "counterplay", "throw_ready", "public_rollout_reconciled", False, BATTLE_CMP_TIE, "revealed_matchup"),
    PVPOKE_STYLE_REPLY: PVPOKE_STYLE_OPPONENT,
    "public_counterplay": Policy("counterplay", "counterplay", "throw_ready", "counterplay", False, BATTLE_CMP_TIE, "revealed_matchup"),
    "public_counterplay_forced": Policy("counterplay", "counterplay", "throw_ready", "counterplay", False, BATTLE_CMP_TIE, "counterplay"),
    "team_reserve_pressure": Policy("team_reserve", "typed_pressure", "throw_ready", "revealed_matchup", False, BATTLE_CMP_TIE, "revealed_matchup"),
    "team_reserve_bank": Policy("team_reserve", "bank_for_coverage", "throw_ready", "stay", False, BATTLE_CMP_TIE, "typed_pressure"),
    "public_threat_pressure": Policy("public_threat", "typed_pressure", "throw_ready", "revealed_matchup", False, BATTLE_CMP_TIE, "revealed_matchup"),
    "public_threat_bank": Policy("public_threat", "bank_for_coverage", "throw_ready", "stay", False, BATTLE_CMP_TIE, "typed_pressure"),
    "survival_protect": Policy("protect", "survival", "throw_ready", "stay", False, BATTLE_CMP_TIE, "typed_pressure"),
    "survival_preserve": Policy("preserve", "survival", "throw_ready", "stay", False, BATTLE_CMP_TIE, "typed_pressure"),
    "protect_cheap": Policy("protect", "cheap", "throw_ready", "stay", False, BATTLE_CMP_TIE),
    "preserve_expensive": Policy("preserve", "expensive", "throw_ready", "stay", False, BATTLE_CMP_TIE),
    "bank_then_throw": Policy("protect", "expensive", "overfarm_one", "stay", False, BATTLE_CMP_TIE),
    "pivot_first": Policy("protect", "cheap", "throw_ready", "swap_first", False, BATTLE_CMP_TIE),
    "post_charge_pivot": Policy("protect", "cheap", "throw_ready", "after_charge_first", False, BATTLE_CMP_TIE),
    "sacrifice": Policy("preserve", "cheap", "throw_ready", "sacrifice", False, BATTLE_CMP_TIE),
    "revealed_matchup_protect": Policy("protect", "typed_pressure", "throw_ready", "revealed_matchup", False, BATTLE_CMP_TIE, "revealed_matchup"),
    "revealed_matchup_preserve": Policy("preserve", "typed_pressure", "throw_ready", "revealed_matchup", False, BATTLE_CMP_TIE, "revealed_matchup"),
    "disguise_first_protect": Policy("disguise_first", "typed_pressure", "throw_ready", "revealed_matchup", False, BATTLE_CMP_TIE, "revealed_matchup"),
    "disguise_fast_pressure": Policy("disguise_first", "disguise_pressure", "throw_ready", "revealed_matchup", False, BATTLE_CMP_TIE, "revealed_matchup"),
    "typed_pressure_protect": Policy("protect", "typed_pressure", "throw_ready", "stay", False, BATTLE_CMP_TIE, "typed_pressure"),
    "typed_pressure_preserve": Policy("preserve", "typed_pressure", "throw_ready", "stay", False, BATTLE_CMP_TIE, "typed_pressure"),
    "bank_for_coverage_protect": Policy("protect", "bank_for_coverage", "throw_ready", "stay", False, BATTLE_CMP_TIE, "typed_pressure"),
    "bank_for_coverage_preserve": Policy("preserve", "bank_for_coverage", "throw_ready", "stay", False, BATTLE_CMP_TIE, "typed_pressure"),
    "belief_action_protect": Policy("protect", "belief_action", "throw_ready", "belief_action", False, BATTLE_CMP_TIE, "typed_pressure"),
    "belief_action_preserve": Policy("preserve", "belief_action", "throw_ready", "belief_action", False, BATTLE_CMP_TIE, "typed_pressure"),
    "catch_guard_protect": Policy("protect", "catch_guard", "throw_ready", "stay", False, BATTLE_CMP_TIE, "typed_pressure"),
    "catch_guard_preserve": Policy("preserve", "catch_guard", "throw_ready", "stay", False, BATTLE_CMP_TIE, "typed_pressure"),
    "public_endgame_protect": Policy("protect", "public_endgame", "throw_ready", "stay", False, BATTLE_CMP_TIE, "typed_pressure"),
    "public_endgame_preserve": Policy("preserve", "public_endgame", "throw_ready", "stay", False, BATTLE_CMP_TIE, "typed_pressure"),
}
DEFAULT_OWN_POLICIES = ("whole_battle",)
_LOADED_ENGINE_SHA256 = engine_fingerprint()
_planned_battle_interrupt = ContextVar("planned_battle_interrupt", default=None)


@lru_cache(maxsize=128)
def _cached_planned_battle(*args, **kwargs):
    # Interruption belongs to the caller, not the trajectory's cache key.
    return run_battle(*args, **kwargs, check_interrupt=_planned_battle_interrupt.get())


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


def modeled_stats(p, build, cpms, ruleset, *, opponent=False):
    """Effective battle stats for an explicit or reference specimen."""
    cp_cap = ruleset['cp_cap']
    level_floor, min_ivs = modeled_acquisition_minima(
        p, ruleset.get("eligibility_mode", "source_released"))
    if build.ivs is not None and any(actual < floor for actual, floor in zip(build.ivs, min_ivs)):
        raise SpecialMechanicRequired(f"{build.species_id} IVs are below the reviewed acquisition floor {min_ivs}")
    bonus = (ruleset["mega_supermax_battle_level_bonus"]
             if ruleset["mega_allowed"] and is_mega_form(p) and build.mega_level == 4 else 0)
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
    elif opponent and build.ivs is None and cp_cap is not None:
        # Rank 1 is a modeling assumption independent of usage data and population averages.
        band = _species_iv_band(p, ruleset, cpms)
        stats = band[0] if band else None
    else:
        stats = (battle_stats(p, build.ivs or (15, 15, 15), 50 + bonus, cpms) if cp_cap is None else
                 best_legal_level(p, build.ivs, cpms, cp_cap=cp_cap, min_level=level_floor)
                 if build.ivs is not None else
                 representative_stats(p, cpms, f'cp{cp_cap}'))
        # A missing/invalid reference is not evidence that every obtainable
        # build is impossible. For tradeable forms keep a deterministic low-IV
        # traded profile if the published one violates its own source floor/cap.
        # Do not invent zero-IV research/mythical specimens to make them fit.
        if (build.ivs is None and cp_cap is not None and
                'untradeable' not in p.get('tags', ()) and
                (stats.cp > cp_cap or stats.level < level_floor)):
            stats = best_legal_level(p, (1, 1, 1), cpms, cp_cap=cp_cap)
    if (stats is None or cp_cap is not None and stats.cp > cp_cap or stats.level > ruleset['maximum_level'] + bonus or
            stats.level < level_floor or any(actual < floor for actual, floor in zip(stats.ivs, min_ivs))):
        raise SpecialMechanicRequired(f"No valid CP-cap {cp_cap}, <=level-{ruleset['maximum_level']} build")
    return stats


def modeled_member(catalog, build, cpms, *, ruleset=None, opponent=False):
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
    stats = modeled_stats(p, build, cpms, ruleset, opponent=opponent)
    fighter, form_options = form_specimen(catalog, build.species_id, stats, cpms, cp_cap)
    fast = Move.from_gm(catalog.moves[build.fast_move])
    form_options.update(alternate_form_moves(catalog, build.species_id, build.fast_move))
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
    return Member(fighter, fast, charged, special_state=state,
                  mega_third_enabled=mega_extra, mega_move_multiplier=multiplier, **form_options)


def make_side(catalog, team, cpms, *, ruleset=None, opponent=False):
    if sum('mega' in catalog.species[b.species_id].get('tags', ()) for b in team) > 1:
        raise SpecialMechanicRequired("Only one Mega may participate on a team")
    return SideState(tuple(modeled_member(catalog, b, cpms, ruleset=ruleset, opponent=opponent) for b in team))


@lru_cache(maxsize=512)
def _public_specimen_band(species_id, base_stats, level_floor, cp_cap, max_level, cpms,
                          min_ivs=(0, 0, 0)):
    """Rank highest legal levels under the public forecast's IV-band assumption."""
    if level_floor > max_level:
        return ()
    pokemon = {"speciesId": species_id, "baseStats": dict(zip(("atk", "def", "hp"), base_stats)),
               "levelFloor": level_floor}
    spreads = product(*(range(floor, 16) for floor in min_ivs))
    if cp_cap is None:
        ranked = [battle_stats(pokemon, ivs, max_level, cpms) for ivs in spreads]
    else:
        ranked = [stats for ivs in spreads
                  if (stats := best_legal_level(pokemon, ivs, cpms, cp_cap=cp_cap, max_level=max_level)) is not None]
    ranked.sort(key=lambda s: (s.stat_product, s.level, s.ivs), reverse=True)
    if not ranked:
        return ()
    # This 98% modeling assumption is independent of usage data and population averages.
    cutoff = 0.98 * ranked[0].stat_product
    return tuple(stats for stats in ranked if stats.stat_product >= cutoff)


def _species_iv_band(pokemon, ruleset, cpms):
    """Infer ordinary specimens without assigning a Best Buddy boost per slot."""
    base_stats = tuple(pokemon["baseStats"][stat] for stat in ("atk", "def", "hp"))
    level_floor, min_ivs = modeled_acquisition_minima(
        pokemon, ruleset.get("eligibility_mode", "source_released"))
    return _public_specimen_band(pokemon["speciesId"], base_stats, level_floor, ruleset["cp_cap"],
                                 ruleset["automatic_reference_maximum_level"], tuple(cpms), min_ivs)


def _matchup_specimen_indices(opponents, their_moves, their_mega, own, own_moves, own_mega):
    selected = {0}

    def keep_splits(values):
        low = high = next(values)
        for index, value in enumerate(values, 1):
            # The band is rank-ordered. A new extreme is the best-ranked
            # specimen across each newly reached line from rank 1.
            if not low <= value <= high:
                selected.add(index)
                low = min(low, value)
                high = max(high, value)

    # The first specimen in each reachable CMP outcome is the best-ranked
    # one for that outcome. Equal Attack has its own resolution path.
    cmp_seen = set()
    for index, opponent in enumerate(opponents):
        relation = (opponent.attack > own.attack) - (opponent.attack < own.attack)
        if relation not in cmp_seen:
            cmp_seen.add(relation)
            selected.add(index)
    for move in their_moves:
        multiplier = their_mega if move.is_mega_move else None
        keep_splits(ordinary_damage(opponent, own, move, mega_move_multiplier=multiplier)
                    for opponent in opponents)
    for move in own_moves:
        multiplier = own_mega if move.is_mega_move else None
        # With integer HP, taking exactly HP damage faints the specimen.
        keep_splits((opponent.hp - 1) // ordinary_damage(own, opponent, move, mega_move_multiplier=multiplier)
                    for opponent in opponents)
    return sorted(selected)


def _opponent_iv_alternatives(catalog, builds, own, opponent, ruleset, cpms):
    """Change one omitted-IV slot at a time from the rank-one lineup."""
    cp_cap = ruleset["cp_cap"]
    if cp_cap is None:
        return
    own_matchups = tuple((m.combatant, (m.fast, *m.charged), m.mega_move_multiplier)
                         for m in own.members)
    for slot, (build, member) in enumerate(zip(builds, opponent.members)):
        if build.ivs is not None or build.level is not None:
            continue
        band = _species_iv_band(catalog.species[build.species_id], ruleset, cpms)
        if len(band) <= 1:
            continue
        specimens = tuple(form_specimen(catalog, build.species_id, stats, cpms, cp_cap)
                          for stats in band[1:])
        combatants = (member.combatant, *(fighter for fighter, _ in specimens))
        moves = member.fast, *member.charged
        selected = set()
        for own_matchup in own_matchups:
            selected.update(_matchup_specimen_indices(
                combatants, moves, member.mega_move_multiplier, *own_matchup))
        for index in sorted(selected - {0}):
            fighter, form_options = specimens[index - 1]
            alternative = replace(member, combatant=fighter, **form_options)
            yield replace(opponent, members=opponent.members[:slot] + (alternative,) + opponent.members[slot + 1:])


def public_rollout_builder(catalog, cpms, ruleset):
    """Project observed attacks on a bounded set of legal joint stat profiles."""
    cpms = tuple(cpms)

    @lru_cache(maxsize=512)
    def build_members(species_id, types, observed_fast, observed_charged, conditions,
                      own_stats, own_moves, own_mega):
        if len(observed_fast) != 1 or not observed_charged:
            return None
        pokemon = catalog.species.get(species_id)
        if (pokemon is None or species_id in SPECIAL_STATE_FORMS or
                pokemon.get("formChange") or pokemon.get("nativeStatBuffs")):
            return None
        source = public_combat_options(catalog, species_id, cpms, ruleset)
        if source is None:
            return None
        fast = next((move for move in source.fast if move.move_id == observed_fast[0]), None)
        charged = tuple(sorted((move for move in source.charged if move.move_id in observed_charged),
                               key=lambda move: move.is_mega_move))
        if fast is None or len(charged) != len(observed_charged):
            return None
        mega_move_seen = charged[-1].is_mega_move
        multiplier = source.mega_multiplier_range[1] if mega_move_seen else None
        try:
            band = _species_iv_band(pokemon, ruleset, cpms)
            if not band:
                return None
            specimens = band[:1]
            if own_stats is not None:
                opponents = tuple(
                    Combatant(species_id, types, s.attack, s.defense, s.hp, shadow=source.shadow,
                              **public_rollout_stat_state(s.hp, *conditions))
                    for s in band
                )
                selected = _matchup_specimen_indices(opponents, (fast, *charged), multiplier,
                                                     own_stats, own_moves, own_mega)
                specimens = tuple(band[i] for i in selected)
            profiles = dict.fromkeys((s.attack, s.defense, s.hp) for s in specimens)
            return tuple(
                Member(Combatant(species_id, types, attack, defense, hp, hp, shadow=source.shadow),
                       fast, charged, mega_third_enabled=mega_move_seen, mega_move_multiplier=multiplier)
                for attack, defense, hp in profiles
            )
        except (ValueError, SpecialMechanicRequired):
            return None

    def from_public_history(seen, own_member):
        conditions = own_stats = own_mega = None
        own_moves = ()
        if own_member is not None:
            conditions = (seen.hp_percent_range, seen.attack_stage_range, seen.defense_stage_range)
            combatant = own_member.combatant
            # Only stats, typing, stages and moves affect the split lines.
            own_stats = replace(combatant, hp=combatant.max_hp, energy=0, shields=0, switch_cooldown_turns=0)
            own_moves = (own_member.fast, *own_member.charged)
            own_mega = own_member.mega_move_multiplier
        return build_members(seen.species_id, seen.types, seen.fast_moves_seen, seen.charged_moves_seen,
                             conditions, own_stats, own_moves, own_mega)

    return PublicRolloutMemberBuilder(from_public_history)


def report_progress(progress, done, total, stage=None):
    """Call a progress hook, including older two-argument callbacks."""
    if progress is None:
        return
    try:
        progress(done, total, stage)
    except TypeError:
        progress(done, total)


def _pool_cache_key(catalog, species, eligibility, ruleset):
    from .experiment_cache import dependencies, digest
    return digest({
        "kind": "source_pool",
        "dependencies": dependencies(catalog),
        "species": species,
        "eligibility": eligibility,
        "ruleset_id": ruleset["ruleset_id"],
    })


def _dump_pool(groups, census):
    return {"groups": [[dex, [build.json() for build in builds]] for dex, builds in groups.items()],
            "census": census}


def _load_pool(payload):
    groups = {}
    for dex, rows in payload["groups"]:
        groups[dex] = [
            Build(row["species_id"], row["fast_move"], tuple(row["charged_moves"]),
                  tuple(row["ivs"]) if "ivs" in row else None, row.get("level"), row.get("mega_level"))
            for row in rows]
    return groups, payload["census"]


def source_pool(catalog, species=None, *, cancelled=None, eligibility="source_released", ruleset=None, progress=None, cache=None):
    """Count every source loadout, reporting explicit model exclusions separately."""
    eligibility_mode({"eligibility_mode": eligibility})
    ruleset = ruleset or ruleset_preflight({'format_id': 'great-hypothesis'}, catalog=catalog)
    ids = sorted(catalog.species) if species is None else species
    if (type(ids) is not list or not ids or
            any(type(s) is not str or s not in catalog.species for s in ids) or len(set(ids)) != len(ids)):
        raise ValueError("candidate_species must contain distinct exact source forms")
    if cache is not None and hasattr(cache, "get_prepared"):
        cached = cache.get_prepared(_pool_cache_key(catalog, species, eligibility, ruleset))
        if cached is not None:
            report_progress(progress, 1, 1, "pool-cached")
            return _load_pool(cached)
    cpms = load_reference_cpm()
    groups = defaultdict(list)
    census = []
    for index, sid in enumerate(ids):
        check_cancelled(cancelled)
        if progress and (index == 0 or index + 1 == len(ids) or index % 40 == 0):
            report_progress(progress, index, len(ids), "pool")
        p = catalog.species[sid]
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
                            modeled_member(catalog, build, cpms, ruleset=ruleset)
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
    result = dict((k, v) for k, v in groups.items() if v), census
    if cache is not None and hasattr(cache, "put_prepared"):
        cache.put_prepared(_pool_cache_key(catalog, species, eligibility, ruleset), _dump_pool(*result))
    return result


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
    anchored = {row["species_id"] for row in anchors}
    anchor_dexes = {catalog.species[sid].get("dex", sid) for sid in anchored}
    excluded = {sid for sid in modeled if sid not in anchored and
                catalog.species[sid].get("dex", sid) in anchor_dexes}
    eligible = (modeled - excluded) | anchored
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


def search_candidates(catalog, request, *, cancelled=None, prepared_pool=None, previous_forms=(), progress=None, cache=None):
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
    candidate_key = None
    if cache is not None and hasattr(cache, "get_prepared"):
        from .experiment_cache import dependencies, digest
        candidate_key = digest({"kind": "candidates", "dependencies": dependencies(catalog),
                                "request": {k: request.get(k) for k in (
                                    "anchors", "candidate_species", "candidate_builds", "max_candidates",
                                    "search_seed", "sampling", "prior_forms", "ruleset_id", "eligibility_mode", "format_id")},
                                "previous_forms": list(previous_forms)})
        cached = cache.get_prepared(candidate_key)
        if cached is not None:
            report_progress(progress, 1, 1, "candidates-cached")
            teams = [tuple(Build(row["species_id"], row["fast_move"], tuple(row["charged_moves"]),
                                 tuple(row["ivs"]) if "ivs" in row else None, row.get("level"), row.get("mega_level"))
                           for row in team) for team in cached["teams"]]
            return teams, cached["coverage"]
    anchors = request.get("anchors", [])
    if type(anchors) is not list or len(anchors) > 3:
        raise ValueError("anchors must be an array with at most three members")
    for anchor in anchors:
        if type(anchor) is not dict or type(anchor.get("species_id")) is not str or anchor["species_id"] not in catalog.species:
            raise ValueError("Anchor requires an exact source species/form")
    require_released(catalog, [a["species_id"] for a in anchors], release_mode, context="Anchor")
    groups, census = (exact_build_pool(catalog, request["candidate_builds"], request.get("candidate_species"), cancelled=cancelled, ruleset=ruleset)
                      if "candidate_builds" in request else prepared_pool if prepared_pool is not None else
                      source_pool(catalog, request.get("candidate_species"), cancelled=cancelled, eligibility=release_mode, ruleset=ruleset, progress=progress, cache=cache))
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
                exact_options = {}
                for option in options:
                    build = parse_build(catalog, {**option.json(),
                        **{k: row[k] for k in ("ivs", "level", "mega_level") if k in row}})
                    if ("candidate_builds" in request and build != option) or build in exact_options:
                        continue
                    modeled_member(catalog, build, cpms, ruleset=ruleset)
                    # An override can turn distinct source profiles into the
                    # same build. Count and sample that build only once.
                    exact_options[build] = None
                options = list(exact_options)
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
    missing = 3 - len(anchor_choices)
    # Count *legal* team selections before deciding exhaustive vs bounded search.
    # A party has at most one boosted buddy AND at most one Mega. Both constraints
    # apply independently; an explicitly level-51 Mega uses one slot of each.
    def profile(build):
        return (int(build.level is not None and build.level > 50),
                int(is_mega_form(catalog.species[build.species_id])))

    def profile_counts(options):
        return Counter(profile(build) for build in options)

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
    space = factorial(3-len(fixed)) * sum(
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
    if space <= limit:
        for chosen_anchors in product(*anchor_choices):
            for dexes in combinations(others, missing):
                for extra in product(*(others[k] for k in dexes)):
                    candidates.extend(order_teams((*chosen_anchors, *extra)))
        method = "exhaustive_within_declared_modelable_pool"
    else:
        rng, seen = Random(seed), set()
        if sampling == "balanced":
            by_form = defaultdict(list)
            dexes_by_profile = defaultdict(set)
            for dex, options in others.items():
                for build in options:
                    cost = profile(build)
                    by_form[build.species_id].append((build, cost))
                    dexes_by_profile[cost].add(dex)
            anchor_suffix = [Counter() for _ in range(len(anchor_choices) + 1)]
            anchor_suffix[-1] = dp[missing]
            for i in range(len(anchor_choices) - 1, -1, -1):
                anchor_suffix[i] = combine_profiles(profile_counts(anchor_choices[i]), anchor_suffix[i + 1])

            @lru_cache(maxsize=4096)
            def can_complete(remaining, used, buddy_left, mega_left):
                if not remaining:
                    return True
                available = [(buddy, mega, dexes, len(dexes) - sum(d in dexes for d in used))
                             for (buddy, mega), dexes in dexes_by_profile.items()
                             if buddy <= buddy_left and mega <= mega_left]
                if remaining == 1:
                    return any(size for _, _, _, size in available)
                # With three slots, at most two future partners remain.
                for buddy_a, mega_a, dexes_a, count_a in available:
                    if not count_a:
                        continue
                    for buddy_b, mega_b, dexes_b, count_b in available:
                        if (count_b and buddy_a + buddy_b <= buddy_left and mega_a + mega_b <= mega_left
                                and (count_a > 1 or count_b > 1 or dexes_a - used != dexes_b - used)):
                            return True
                return False
        exposure = Counter(previous_forms)
        # Species-balanced sampling keeps rare/off-meta species eligible without
        # million-moveset Smeargle pools dominating the draw. It is not a meta prior.
        for _ in range(limit * 100):
            check_cancelled(cancelled)
            if sampling == "balanced":
                buddy_left = mega_left = 1
                chosen = []
                for i, options in enumerate(anchor_choices):
                    feasible = []
                    for build in options:
                        buddy, mega = profile(build)
                        if any(buddy + tail_buddy <= buddy_left and mega + tail_mega <= mega_left
                               for tail_buddy, tail_mega in anchor_suffix[i + 1]):
                            feasible.append(build)
                    build = rng.choice(feasible)
                    chosen.append(build)
                    buddy, mega = profile(build)
                    buddy_left -= buddy
                    mega_left -= mega

                used = frozenset(anchor_dex)
                for remaining in range(missing - 1, -1, -1):
                    eligible = {}
                    for sid, builds in by_form.items():
                        dex = catalog.species[sid].get("dex", sid)
                        if dex in used:
                            continue
                        next_used = used | {dex}
                        legal = [build for build, (buddy, mega) in builds
                                 if buddy <= buddy_left and mega <= mega_left and
                                 can_complete(remaining, next_used, buddy_left - buddy, mega_left - mega)]
                        if legal:
                            eligible[sid] = legal
                    minimum = min(exposure[sid] for sid in eligible)
                    sid = rng.choice([sid for sid in eligible if exposure[sid] == minimum])
                    build = rng.choice(eligible[sid])
                    chosen.append(build)
                    used |= {catalog.species[sid].get("dex", sid)}
                    buddy, mega = profile(build)
                    buddy_left -= buddy
                    mega_left -= mega
            else:
                chosen = tuple(rng.choice(v) for v in anchor_choices)
                dexes = rng.sample(list(others), missing)
                chosen += tuple(rng.choice(others[k]) for k in dexes)
            ordered = list(order_teams(chosen))
            if not ordered:
                continue
            team = rng.choice(ordered)
            if team not in seen:
                seen.add(team)
                candidates.append(team)
                exposure.update(member.species_id for member in team)
            if len(candidates) == limit:
                break
        method = ("seeded_least_represented_form_sample_no_popularity_filter" if sampling == "balanced"
                  else "seeded_species_balanced_sample_no_popularity_or_roster_filter")
    coverage = {
        "method": method, "search_seed": seed, "eligibility_mode": release_mode,
        "candidate_pool_basis": "declared_exact_stat_and_equipment_profiles" if "candidate_builds" in request else "source_loadouts",
        "declared_source_forms": len(census), "all_pinned_source_forms": len(catalog.species),
        "source_loadouts_in_declared_pool": sum(r["source_loadouts"] for r in census),
        "modelable_ordered_team_hypotheses": space,
        "evaluated_candidate_teams": len(candidates),
        "exhaustive_in_declared_modelable_pool": len(candidates) == space,
        "exhaustive_in_all_source_forms": False,
        "census": census,
        "iv_assumption": "published_source_reference_or_feasible_traded_fallback_except_explicit_IV_anchors",
        "no_claim_of_all_IV_or_special_form_search": True,
        "sampling": sampling, "form_coverage": form_coverage(catalog, candidates, census, anchors=anchors, previous_forms=previous_forms),
    }
    if candidate_key is not None:
        cache.put_prepared(candidate_key, {"teams": [[member.json() for member in team] for team in candidates],
                                           "coverage": coverage})
    return candidates, coverage
    if candidate_key is not None:
        cache.put_prepared(candidate_key, {"teams": [[member.json() for member in team] for team in candidates],
                                           "coverage": coverage})
    return candidates, coverage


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


def parse_scenarios(catalog, raw):
    if type(raw) is not list or not 1 <= len(raw) <= 30:
        raise ValueError("Provide 1..30 complete explicit opponent scenarios")
    scenarios, ids = [], set()
    for row in raw:
        obj(row, {"id", "team", "weight", "basis", "source_ref", "evidence"}, {"id", "team", "basis"})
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


def policy_names(value, *, own=False):
    if (type(value) is not list or not 1 <= len(value) <= len(POLICIES) or
            any(type(x) is not str or x not in POLICIES for x in value) or len(set(value)) != len(value)):
        raise ValueError("Choose distinct named non-oracle research policies")
    if own and PVPOKE_STYLE_REPLY in value:
        raise ValueError("pvpoke_style_reply is an opponent policy")
    return value


def _unsupported_battle(exc):
    return {"status": "unsupported", "reason": str(exc), "utility": None,
            "events": [], "eligible_for_strategic_ranking": False}


_WORKER_CATALOG = None


def _init_battle_worker():
    global _WORKER_CATALOG
    from .catalog import Catalog
    _WORKER_CATALOG = Catalog.pinned()


def _battle_worker(job):
    team, opponent, pa, pb, seed, cap, ruleset, elapsed, kwargs = job
    return battle_cell(_WORKER_CATALOG, team, opponent, pa, pb, seed, BATTLE_CMP_TIE, cap,
                       load_reference_cpm(), ruleset=ruleset, elapsed_clock_model=elapsed,
                       **kwargs)


def battle_workers():
    import os
    raw = os.environ.get("COUNTERCURRENT_BATTLE_WORKERS", "").strip()
    if raw:
        return max(1, int(raw))
    # Keep the default serial. Process pools re-import the caller, and the
    # hosted worker count is not known here. Set COUNTERCURRENT_BATTLE_WORKERS
    # to use more than one process from a guarded entry point.
    return 1


def battle_cache_fields(deps, own, opponent, pa, pb, seed, cap, *, ruleset, elapsed_clock_model=None):
    """Shared identity before adding charge commitments or execution inputs."""
    # Eligibility changes acquisition floors, inferred IVs and public forecasts
    # even when the submitted builds and league ruleset ID are identical.
    fields = {"dependencies": deps, "own": team_json(own), "opponent": team_json(opponent),
              "pa": pa, "pb": pb, "seed": seed, "tie": BATTLE_CMP_TIE, "cap": cap,
              "ruleset_id": ruleset["ruleset_id"], "eligibility_mode": ruleset["eligibility_mode"]}
    if elapsed_clock_model is not None:
        fields["elapsed_clock_model"] = asdict(elapsed_clock_model)
    return fields


def battle_cell(catalog, own, opponent, pa, pb, seed, tie, cap, cpms, *,
                execution_profile=None, execution_seed=0, charge_allowlists=None,
                charge_phases=None, ruleset=None, elapsed_clock_model=None, own_replacement=None,
                own_switch=None, reserve_prior=None, cancelled=None, opponent_iv_band=False):
    """Run a battle with the caller's explicit exact-Attack tie policy."""
    from dataclasses import replace
    check_cancelled(cancelled)
    if charge_allowlists is not None and charge_phases is not None:
        raise ValueError('charge allowlists and shield-phase commitments cannot be combined')
    try:
        a = make_side(catalog, own, cpms, ruleset=ruleset)
        b = make_side(catalog, opponent, cpms, ruleset=ruleset, opponent=True)
        own_policy, opponent_policy = POLICIES[pa], POLICIES[pb]
        if own_replacement is not None:
            # Explicit faint-replacement override (e.g. the lead-only team
            # search's public back-line choice); validated by Policy.
            own_policy = replace(own_policy, replacement=own_replacement)
        if own_switch is not None:
            own_policy = replace(own_policy, switch=own_switch)
        knowledge = None
        if any(POLICIES[p].charge in {'public_endgame', 'survival'} for p in (pa, pb)):
            knowledge = {}
            for species_id in {build.species_id for build in (*own, *opponent)}:
                options = public_move_options(catalog, species_id)
                if options is not None:
                    knowledge[species_id] = options
        combat_knowledge = None
        if any(p.charge == "survival" or p.shield in {"public_threat", "team_reserve", "counterplay"}
               or p.replacement == "counterplay" for p in (own_policy, opponent_policy)):
            effective_rules = ruleset or ruleset_preflight({'format_id': 'great-hypothesis'}, catalog=catalog)
            combat_knowledge = {}
            for species_id in {build.species_id for build in (*own, *opponent)}:
                options = public_combat_options(catalog, species_id, cpms, effective_rules)
                if options is not None:
                    combat_knowledge[species_id] = options
        evaluate = run_battle
        if "whole_battle" in (own_policy.charge, opponent_policy.charge) and knowledge is None and combat_knowledge is None:
            # The battery still reports every declared cell. Reuse a trajectory
            # when its RNG or CMP branch cannot change any legal resolution.
            evaluate = _cached_planned_battle
            members = a.members + b.members
            if not any(move is not None and 0 < effect_probability(move) < 1
                       for member in members for move in (*member.charged, member.aura_wheel_dark)):
                seed = None
        projected_member = None
        if any(policy.switch in PUBLIC_ROLLOUT_SWITCHES or policy.replacement == "public_rollout"
               for policy in (own_policy, opponent_policy)):
            effective_rules = ruleset or ruleset_preflight({"format_id": "great-hypothesis"}, catalog=catalog)
            projected_member = public_rollout_builder(catalog, cpms, effective_rules)
            evaluate = run_battle
        interrupt = (lambda: check_cancelled(cancelled)) if cancelled is not None else None
        own_policy = replace(own_policy, cmp_tie=tie)
        token = _planned_battle_interrupt.set(interrupt) if evaluate is _cached_planned_battle else None

        def simulate(foe):
            try:
                trace = evaluate(a, foe, own_policy, opponent_policy,
                                 chance_seed=seed, max_turns=cap, execution_a=execution_profile,
                                 execution_seed_a=execution_seed, charge_allowlists_a=charge_allowlists,
                                 charge_phases_a=charge_phases, public_moves=knowledge,
                                 public_combat=combat_knowledge, fresh_battle=True, elapsed_clock_model=elapsed_clock_model,
                                 public_rollout_member=projected_member, reserve_prior=reserve_prior,
                                 **({'check_interrupt': interrupt} if token is None else {}))
            except SpecialMechanicRequired as exc:
                return _unsupported_battle(exc)
            utility = (1 if trace.winner == "a" else 0 if trace.winner == "b"
                       else .5 if trace.reason == "faint" else None)
            return {"status": "resolved" if utility is not None else "incomplete",
                    "reason": trace.reason, "winner": trace.winner, "utility": utility,
                    "turns": trace.turns, "events": list(trace.events),
                    "remaining_hp": {"a": [m.combatant.hp for m in trace.a.members],
                                     "b": [m.combatant.hp for m in trace.b.members]},
                    "eligible_for_strategic_ranking": trace.eligible_for_strategic_ranking}

        try:
            result = simulate(b)
            if opponent_iv_band and (worst := result["utility"]) != 0:
                effective_rules = ruleset or ruleset_preflight({"format_id": "great-hypothesis"}, catalog=catalog)
                for variant in _opponent_iv_alternatives(catalog, opponent, a, b, effective_rules, cpms):
                    check_cancelled(cancelled)
                    possible = simulate(variant)
                    utility = possible["utility"]
                    # A witnessed loss already reaches the worst possible score.
                    # Otherwise an unresolved specimen leaves the worst result unknown.
                    if utility == 0:
                        return possible
                    if worst is not None and (utility is None or utility < worst):
                        result, worst = possible, utility
            return result
        finally:
            if token is not None:
                _planned_battle_interrupt.reset(token)
    except SpecialMechanicRequired as exc:
        return _unsupported_battle(exc)


def _bounds(cells):
    total = sum(c["weight"] for c in cells)
    return [sum(c["weight"] * (c["result"]["utility"] if c["result"]["utility"] is not None else edge)
                for c in cells) / total for edge in (0, 1)]


def parse_elapsed_clock(raw):
    if raw is None:
        return None
    obj(raw, {"extra_ms_per_charge", "evidence_basis", "source_id"}, {"extra_ms_per_charge"})
    return ElapsedClockModel(**raw)


def experiment_request(catalog, request, *, cache=None, progress=None, cancelled=None, prepared_pool=None):
    """Run an auditable finite experimental comparison. No roster or human prior."""
    if engine_fingerprint() != _LOADED_ENGINE_SHA256:
        raise ValueError("Engine files changed after import; restart Python before running experiments")
    catalog = Catalog.snapshot(catalog)
    request = deepcopy(request)
    obj(request, {"mode", "format_id", "cp_cap", "team", "alternatives", "anchors", "locked_slots",
                  "candidate_species", "candidate_builds", "max_candidates", "search_seed", "scenarios", "own_policies",
                  "opponent_policies", "seeds", "max_turns", "max_battles", "sampling", "prior_forms", "ruleset_id", "eligibility_mode", "charge_strategy_mode", "charge_allowlists", "charge_phases", "elapsed_clock_model"},
        {"mode", "format_id", "scenarios"})
    ruleset = ruleset_preflight(request, catalog=catalog)
    preflight_own_forms(catalog, request)
    charge_mode = strategy_mode(request)
    elapsed_clock_model = parse_elapsed_clock(request.get("elapsed_clock_model"))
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
    scenarios = parse_scenarios(catalog, request["scenarios"])
    require_format_forms(catalog, [b.species_id for _, t, *_ in scenarios for b in t], ruleset, context='Opponent scenarios')
    require_released(catalog, [b.species_id for _, t, *_ in scenarios for b in t], ruleset["eligibility_mode"], context="Opponent scenarios")
    own_policies = policy_names(request.get("own_policies", list(DEFAULT_OWN_POLICIES)), own=True)
    opponent_policies = policy_names(request.get("opponent_policies", ["protect_cheap", "preserve_expensive"]))
    seeds = request.get("seeds", [0, 1])
    if (type(seeds) is not list or not 1 <= len(seeds) <= 20 or
            any(type(s) is not int for s in seeds) or len(set(seeds)) != len(seeds)):
        raise ValueError("seeds must be an array of 1..20 distinct integers")
    for seed in seeds:
        count(seed, 0, 2**31 - 1, "chance seed")
    cap = count(request.get("max_turns", 900), 1, 1800, "max_turns")
    budget = count(request.get("max_battles", 5000), 1, 100000, "max_battles")
    candidates, coverage = (search_candidates(catalog, request, cancelled=cancelled, prepared_pool=prepared_pool, cache=cache, progress=progress) if request["mode"] == "search"
                            else review_candidates(catalog, request, cancelled=cancelled))
    full_masks = [battle_charge_moves(catalog, team, ruleset=ruleset) for team in candidates]
    masks_by_team = [charge_masks(team, charge_mode, request.get("charge_allowlists"), equipped=full,
                                  fixed_phases=request.get("charge_phases"))
                     for team, full in zip(candidates, full_masks)]
    estimated = sum(len(masks) for masks in masks_by_team) * len(scenarios) * len(own_policies) * len(opponent_policies) * len(seeds)
    if estimated > budget:
        raise ValueError(f"Battery requires {estimated} cells, exceeding max_battles={budget}; reduce the declared battery")
    deps = dependencies(catalog)
    cpms = load_reference_cpm()
    scenario_total = sum(s[2] for s in scenarios)
    cells_per_scenario = len(own_policies) * len(opponent_policies) * len(seeds)
    all_cells, rows = [], []
    done = 0
    record_labels = (charge_mode in ("all_subsets", "shield_phases") or
                     "charge_allowlists" in request or "charge_phases" in request)
    for team, masks, full_mask in zip(candidates, masks_by_team, full_masks):
        cells = []
        pending = []
        for (sid, opponent, weight, basis), pa, pb, seed, mask in product(
                scenarios, own_policies, opponent_policies, seeds, masks):
            check_cancelled(cancelled)
            described = describe_commitment(mask, full_mask)
            key_data = battle_cache_fields(deps, team, opponent, pa, pb, seed, cap,
                                           ruleset=ruleset, elapsed_clock_model=elapsed_clock_model)
            key_data.update(described["cache"])
            key = digest(key_data)
            result = cached_battle_result(cache, key, max_turns=cap)
            if result is None:
                pending.append((key, (team, opponent, pa, pb, seed, cap, ruleset, elapsed_clock_model, described["kwargs"])))
                result = {"pending": key}
            cells.append({"scenario_id": sid, "own_policy": pa, "opponent_policy": pb,
                          "seed": seed, "cmp_tie": BATTLE_CMP_TIE, "weight": weight / scenario_total / cells_per_scenario,
                          "result": result, **(described["label"] if record_labels else {})})
            done += 1
            if progress is not None and result.get("pending") is None:
                progress(done, estimated)
        if pending:
            workers = battle_workers()
            computed = []
            if workers > 1 and len(pending) > 1:
                try:
                    from concurrent.futures import ProcessPoolExecutor
                    import multiprocessing
                    with ProcessPoolExecutor(max_workers=workers, mp_context=multiprocessing.get_context("spawn"),
                                             initializer=_init_battle_worker) as pool:
                        computed = list(pool.map(_battle_worker, [job for _, job in pending]))
                except Exception:
                    computed = []
            if not computed:
                for _, job in pending:
                    team, opponent, pa, pb, seed, cap, ruleset, elapsed, kwargs = job
                    computed.append(battle_cell(catalog, team, opponent, pa, pb, seed, BATTLE_CMP_TIE, cap, cpms,
                                                ruleset=ruleset, elapsed_clock_model=elapsed, cancelled=cancelled, **kwargs))
            by_key = {}
            for (key, _), result in zip(pending, computed):
                validate_battle_result(result, max_turns=cap)
                if cache is not None:
                    cache.put(key, result)
                by_key[key] = result
            for cell in cells:
                if isinstance(cell["result"], dict) and "pending" in cell["result"]:
                    cell["result"] = by_key[cell["result"]["pending"]]
            if progress is not None:
                progress(done, estimated)
            pending = []
        strategy_rows = []
        for pa, mask in product(own_policies, masks):
            described = describe_commitment(mask, full_mask)
            if record_labels:
                indexes = [i for i, c in enumerate(cells) if c["own_policy"] == pa and
                           all(c.get(key) == value for key, value in described["label"].items())]
            else:
                indexes = [i for i, c in enumerate(cells) if c["own_policy"] == pa]
            chosen = [cells[i] for i in indexes]
            adversarial = {pb: _bounds([c for c in chosen if c["opponent_policy"] == pb])
                           for pb in opponent_policies}
            strategy_rows.append({"strategy_id": digest({"policy": pa, **described["identity"]}),
                                  "policy": pa, **described["identity"],
                                  "cell_indexes": indexes,
                                  "battery_utility_bounds": _bounds(chosen),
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
            return (row["worst_opponent_policy_lower_bound"], row["battery_utility_bounds"][0],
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
        bounds = _bounds(best_cells)
        failures = [c for c in best_cells if c["result"]["utility"] == 0]
        identifier = digest(team_json(team))
        rows.append({"team_id": identifier, "team": team_json(team),
                     "team_characteristics": describe_team(catalog,team,ruleset),
                     "source_legality": team_source_legality(catalog, team, ruleset["eligibility_mode"]),
                     "best_tested_policy": best, "policy_results": policies,
                     "cells": cells,
                     "battery_utility_bounds": bounds,
                     "robust_tested_policy_lower_bound": policies[best]["worst_opponent_policy_lower_bound"],
                     "resolved_cells": sum(c["result"]["status"] == "resolved" for c in cells),
                     "total_cells": len(cells),
                     "unresolved_reasons": dict(Counter(c["result"]["reason"] for c in cells
                                                        if c["result"]["status"] != "resolved")),
                     "scenario_bounds": {sid: _bounds([c for c in best_cells if c["scenario_id"] == sid])
                                         for sid, *_ in scenarios},
                     "playbook": {"policy": asdict(POLICIES[best]), "status": "research_policy_description",
                                  "human_execution_quality_verified": False},
                     "failure_examples": failures[:2],
                     "eligible_for_strategic_ranking": False})
        if len(opponent_policies) > 1:
            rows[-1]["opponent_behavior_range"] = opponent_behavior_range(selected["opponent_policy_bounds"])
        if full_mask != tuple(b.charged_moves for b in team):
            rows[-1]['battle_charged_moves'] = mask_json(full_mask)
        if record_labels:
            recorded = {"best_tested_strategy_id": selected["strategy_id"], "strategy_results": strategy_rows,
                        "full_equipment_policy_results": fixed_policies}
            if "charge_phases" in selected:
                recorded["best_tested_charge_phases"] = selected["charge_phases"]
                rows[-1]["playbook"]["charge_phases"] = selected["charge_phases"]
            else:
                recorded["best_tested_charge_allowlists"] = selected["charge_allowlists"]
                rows[-1]["playbook"]["charge_allowlists"] = selected["charge_allowlists"]
            rows[-1].update(recorded)
            if charge_mode == "shield_phases":
                static_rows = [r for r in strategy_rows if "charge_phases" not in r]
                if static_rows:
                    best_static = max(static_rows, key=strategy_objective)
                    rows[-1]["shield_phase_objective_not_worse_than_static"] = (
                        strategy_objective(selected)[:2] >= strategy_objective(best_static)[:2])
        if charge_mode == "all_subsets":
            full_cells = [c for c in cells if c.get("charge_allowlists") == mask_json(full_mask)]
        elif charge_mode == "shield_phases":
            full_label = describe_commitment(tuple((moves, moves) for moves in full_mask), full_mask)["label"]
            full_cells = [c for c in cells if all(c.get(key) == value for key, value in full_label.items())]
        else:
            full_cells = cells
        all_cells.append(full_cells)
    if request["mode"] == "review":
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
    rows.sort(key=lambda r: (-r["robust_tested_policy_lower_bound"],
                            -r["battery_utility_bounds"][0], r["team_id"]))
    if dependencies(catalog) != deps:
        raise ValueError("Dependencies changed during the experiment; refusing a mixed-version report")
    return {
        "status": "experimental_full_team_comparison", "format_id": request["format_id"], "ruleset": ruleset,
        "run_id": digest({"request": request, "dependencies": deps}),
        "dependencies": deps, "request": request, "coverage": coverage,
        "original_team_id": original_id, "results": rows,
        "battery_cells": done, "cache": {"hits": cache.hits, "misses": cache.misses} if cache else None,
        "charge_strategy_mode": charge_mode,
        "contingent_strategy_space_exhausted": False,
        "scenario_weight_basis": "caller_declared_sensitivity_weights_not_GBL_population_probabilities",
        "human_behavior_model_used": False,
        "switch_timing_model": {"mode": "off", "seed": None},
        "elapsed_clock_model": asdict(elapsed_clock_model) if elapsed_clock_model else None,
        "elapsed_clock_calibrated_to_live_play": False,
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

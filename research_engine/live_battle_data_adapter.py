"""Live battle-data adapter for the Universal Great League project.

The adapter intentionally separates two layers:

1. Deterministic mechanical records derived from a refreshed PvPoke Game Master and
   Pokemon.js CPM table. These records are IV-blind at discovery time except for the
   neutral/reference IV spread supplied by the Game Master for cp1500 calibration.
2. Contextual team/meta features, which require an explicit failure chain and/or opponent
   response set. The adapter does not fabricate context-dependent values such as
   counter-lure fit or closer-counter removal from species stats alone.

This module is ranking-independent. It enumerates every legal ordinary fast/charged branch,
including one-charged fallback sets for species/forms whose ordinary pool contains only one
charged move. Dynamic battle mechanics are retained and routed for state-aware simulation.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations
from math import ceil, floor, isfinite, sqrt
import json
import re
from typing import Any, Dict, Iterable, Iterator, List, Mapping, MutableMapping, Optional, Sequence, Tuple

if __package__:
    from .pinned_pvpoke_scalars import (
        SHADOW_ATTACK as SHADOW_ATTACK_MULTIPLIER,
        SHADOW_DEFENSE as SHADOW_DEFENSE_MULTIPLIER,
        STAB as STAB_MULTIPLIER,
    )
else:
    from pinned_pvpoke_scalars import (
        SHADOW_ATTACK as SHADOW_ATTACK_MULTIPLIER,
        SHADOW_DEFENSE as SHADOW_DEFENSE_MULTIPLIER,
        STAB as STAB_MULTIPLIER,
    )

CP_CAP = 1500

DYNAMIC_SPECIES_IDS = {
    "smeargle",
    "aegislash",
    "aegislash_shield",
    "mimikyu",
    "cramorant",
    "morpeko_full_belly",
}

# Pokemon GO uses the main-series super-effective/resisted type relationships with its own
# numeric damage multipliers. For wall detection we only need the relation (<1, =1, >1), so
# symbolic multipliers are sufficient and avoid coupling the adapter to damage constants.
_TYPES = (
    "normal", "fire", "water", "electric", "grass", "ice", "fighting", "poison",
    "ground", "flying", "psychic", "bug", "rock", "ghost", "dragon", "dark", "steel", "fairy",
)

_SUPER = {
    "normal": set(),
    "fire": {"grass", "ice", "bug", "steel"},
    "water": {"fire", "ground", "rock"},
    "electric": {"water", "flying"},
    "grass": {"water", "ground", "rock"},
    "ice": {"grass", "ground", "flying", "dragon"},
    "fighting": {"normal", "ice", "rock", "dark", "steel"},
    "poison": {"grass", "fairy"},
    "ground": {"fire", "electric", "poison", "rock", "steel"},
    "flying": {"grass", "fighting", "bug"},
    "psychic": {"fighting", "poison"},
    "bug": {"grass", "psychic", "dark"},
    "rock": {"fire", "ice", "flying", "bug"},
    "ghost": {"psychic", "ghost"},
    "dragon": {"dragon"},
    "dark": {"psychic", "ghost"},
    "steel": {"ice", "rock", "fairy"},
    "fairy": {"fighting", "dragon", "dark"},
}

_RESIST = {
    "normal": {"rock", "steel"},
    "fire": {"fire", "water", "rock", "dragon"},
    "water": {"water", "grass", "dragon"},
    "electric": {"electric", "grass", "dragon"},
    "grass": {"fire", "grass", "poison", "flying", "bug", "dragon", "steel"},
    "ice": {"fire", "water", "ice", "steel"},
    "fighting": {"poison", "flying", "psychic", "bug", "fairy"},
    "poison": {"poison", "ground", "rock", "ghost"},
    "ground": {"grass", "bug"},
    "flying": {"electric", "rock", "steel"},
    "psychic": {"psychic", "steel"},
    "bug": {"fire", "fighting", "poison", "flying", "ghost", "steel", "fairy"},
    "rock": {"fighting", "ground", "steel"},
    "ghost": {"dark"},
    "dragon": {"steel"},
    "dark": {"fighting", "dark", "fairy"},
    "steel": {"fire", "water", "electric", "steel"},
    "fairy": {"fire", "poison", "steel"},
}

# Main-series immunities become deep resistances in GO, so they remain on the resisted side
# for wall detection.
_DEEP_RESIST = {
    "normal": {"ghost"},
    "electric": {"ground"},
    "fighting": {"ghost"},
    "poison": {"steel"},
    "ground": {"flying"},
    "psychic": {"dark"},
    "ghost": {"normal"},
    "dragon": {"fairy"},
}


def type_relation(attack_type: str, defender_types: Sequence[str]) -> int:
    """Return -1 resisted overall, 0 neutral overall, +1 super-effective overall.

    For dual typings this combines per-type relations multiplicatively in sign-space:
    each weakness contributes +1, resistance -1, and immunity-style
    double resistance -2 (0.390625 = 0.625 ** 2). These must not cancel
    a secondary weakness into a false neutral result.
    """
    if attack_type not in _SUPER:
        raise ValueError(f"Unrecognized attacking type: {attack_type!r}")
    if (type(defender_types) not in (list, tuple) or
            not 1 <= len(defender_types) <= 2 or
            defender_types[0] == "none" or
            any(type(t) is not str or (t != "none" and t not in _SUPER)
                for t in defender_types) or
            len(set(defender_types)) != len(defender_types)):
        raise ValueError("Defender must have one or two distinct recognized types")
    exponent = 0
    for dt in defender_types:
        if dt == "none":
            continue
        if dt in _SUPER.get(attack_type, ()):
            exponent += 1
        elif dt in _DEEP_RESIST.get(attack_type, ()):
            exponent -= 2
        elif dt in _RESIST.get(attack_type, ()):
            exponent -= 1
    return 1 if exponent > 0 else -1 if exponent < 0 else 0


def all_defensive_type_combinations() -> Tuple[Tuple[str, ...], ...]:
    mono = [(t,) for t in _TYPES]
    dual = list(combinations(_TYPES, 2))
    return tuple(mono + dual)


DEFENSIVE_TYPE_COMBINATIONS = all_defensive_type_combinations()


@dataclass(frozen=True)
class ReferenceStats:
    level: float
    attack_iv: int
    defense_iv: int
    stamina_iv: int
    attack: float
    defense: float
    hp: int
    effective_attack: float
    effective_defense: float
    bulk_index: float
    stat_product: float
    cp: int


@dataclass(frozen=True)
class MechanicalMovesetRecord:
    key: str
    species_id: str
    species_name: str
    types: Tuple[str, ...]
    fast_move: str
    charged_moves: Tuple[str, ...]
    tags: Tuple[str, ...]
    search_tier: str
    requires_state_simulator: bool
    reference: ReferenceStats
    fast_dpt: float
    fast_ept: float
    fast_turns: int
    fast_pressure_score: float
    first_pressure_turns: int
    first_pressure_fast_moves: int
    cheapest_charge_energy: int
    best_charge_dpe: float
    charged_efficiency_score: float
    nuke_threat_score: float
    wall_fraction: float
    neutral_or_better_fraction: float
    super_effective_fraction: float
    bait_nuke_geometry: bool
    guaranteed_opponent_debuff: bool
    guaranteed_self_buff: bool
    self_debuff_present: bool
    move_type_count: int
    neutral_throughput_raw: float
    cashout_margin_raw: float
    farm_risk_raw: float
    static_execution_burden_raw: float
    source_flags: Tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class BroadUniverseAudit:
    released: int
    released_non_synthetic: int
    explicit_gl_ineligible_overlap: int
    minimum_level_failures: Tuple[Tuple[str, float, int], ...]
    final_entries: int
    ordinary_entries: int
    shadow_entries: int
    mega_entries: int


@dataclass(frozen=True)
class EnumerationAudit:
    two_charged_sets: int
    one_charged_fallback_sets: int
    total_executable_ordinary_sets: int
    single_charged_entries: int
    extra_charged_entries: int


@dataclass(frozen=True)
class StaticCalibration:
    neutral_pressure_sorted: Tuple[float, ...]
    cashout_margin_sorted: Tuple[float, ...]
    farm_risk_sorted: Tuple[float, ...]
    execution_burden_sorted: Tuple[float, ...]

    @staticmethod
    def _percentile(sorted_values: Sequence[float], value: float) -> float:
        if not sorted_values:
            return 0.0
        # bisect_right implemented locally to keep imports small.
        lo, hi = 0, len(sorted_values)
        while lo < hi:
            mid = (lo + hi) // 2
            if value < sorted_values[mid]:
                hi = mid
            else:
                lo = mid + 1
        return lo / len(sorted_values)

    def normalized_static_features(self, record: MechanicalMovesetRecord) -> Dict[str, float]:
        neutral = self._percentile(self.neutral_pressure_sorted, record.neutral_throughput_raw)
        cashout = self._percentile(self.cashout_margin_sorted, record.cashout_margin_raw)
        # Higher raw farm risk and execution burden are worse, and engine features preserve that
        # direction directly rather than inverting them into a disguised score.
        farm = self._percentile(self.farm_risk_sorted, record.farm_risk_raw)
        execution = self._percentile(self.execution_burden_sorted, record.static_execution_burden_raw)
        return {
            "neutral_pressure": neutral,
            "cashout_reliability": cashout,
            "farm_risk": farm,
            "execution_burden": execution,
            "first_pressure_turns": float(record.first_pressure_turns),
            "wall_fraction": record.wall_fraction,
        }


class LiveBattleDataAdapter:
    def __init__(self, gamemaster: Mapping[str, Any], cpms: Sequence[float]):
        self.gm = gamemaster
        self.cpms = tuple(float(x) for x in cpms)
        self.move_by_id = {m["moveId"]: m for m in gamemaster.get("moves", [])}
        self.gl_ineligible = set(gamemaster.get("greatLeagueIneligible", []))

    @classmethod
    def from_text(cls, gamemaster_json: str, pokemon_js: str) -> "LiveBattleDataAdapter":
        return cls(json.loads(gamemaster_json), parse_cpms(pokemon_js))

    def cpm(self, level: float) -> float:
        if type(level) not in (int, float) or not isfinite(level):
            raise ValueError("Level must be a finite numeric half-level")
        offset = (level - 1.0) * 2.0
        if abs(offset - round(offset)) > 1e-9:
            raise ValueError("Level must be on a half-level boundary")
        idx = round(offset)
        if idx < 0 or idx >= len(self.cpms):
            raise ValueError(f"Level {level} is outside CPM table")
        return self.cpms[idx]

    def cp(self, p: Mapping[str, Any], level: float, ivs: Tuple[int, int, int]) -> int:
        if (type(ivs) not in (tuple, list) or len(ivs) != 3 or
                any(type(iv) is not int or not 0 <= iv <= 15 for iv in ivs)):
            raise ValueError("IVs must be exactly three integers in [0, 15]")
        a, d, s = ivs
        b = p["baseStats"]
        cpm = self.cpm(level)
        return max(10, floor((b["atk"] + a) * sqrt(b["def"] + d) * sqrt(b["hp"] + s) * cpm * cpm / 10.0))

    def broad_gl_universe(self) -> Tuple[List[Mapping[str, Any]], BroadUniverseAudit]:
        pokemon = list(self.gm.get("pokemon", []))
        released = [p for p in pokemon if p.get("released")]
        non_synth = [p for p in released if not {"duplicate", "duplicate1500"}.intersection(p.get("tags", []))]
        explicit_overlap = [p for p in non_synth if p.get("speciesId") in self.gl_ineligible]
        after_explicit = [p for p in non_synth if p.get("speciesId") not in self.gl_ineligible]
        floor_failures = []
        final = []
        for p in after_explicit:
            lf = p.get("levelFloor")
            if lf is not None:
                min_cp = self.cp(p, float(lf), (0, 0, 0))
                if min_cp > CP_CAP:
                    floor_failures.append((p["speciesId"], float(lf), min_cp))
                    continue
            final.append(p)
        ordinary = sum(1 for p in final if "shadow" not in p.get("tags", []) and "mega" not in p.get("tags", []))
        shadow = sum(1 for p in final if "shadow" in p.get("tags", []))
        mega = sum(1 for p in final if "mega" in p.get("tags", []))
        return final, BroadUniverseAudit(
            released=len(released),
            released_non_synthetic=len(non_synth),
            explicit_gl_ineligible_overlap=len(explicit_overlap),
            minimum_level_failures=tuple(floor_failures),
            final_entries=len(final),
            ordinary_entries=ordinary,
            shadow_entries=shadow,
            mega_entries=mega,
        )

    @staticmethod
    def _filter_applies(filter_rule: Mapping[str, Any], league_cp: int) -> bool:
        leagues = filter_rule.get("leagues")
        return not leagues or league_cp in leagues

    @staticmethod
    def _filter_matches(p: Mapping[str, Any], filter_rule: Mapping[str, Any]) -> bool:
        values = set(filter_rule.get("values") or [])
        if not values:
            return False
        ft = filter_rule.get("filterType")
        if ft == "id":
            return p.get("speciesId") in values
        if ft == "type":
            return bool(values.intersection(t for t in p.get("types", []) if t != "none"))
        if ft == "tag":
            return bool(values.intersection(p.get("tags", [])))
        if ft == "move":
            pool = set(p.get("fastMoves", [])) | set(p.get("chargedMoves", [])) | set(p.get("extraChargedMoves", []))
            return bool(values.intersection(pool))
        if ft == "evolution":
            # Current PvPoke Little Cup uses value 1 to mean "can evolve". Keep this narrow
            # rather than guessing unsupported future evolution semantics.
            can_evolve = bool((p.get("family") or {}).get("evolutions"))
            return (1 in values and can_evolve) or (0 in values and not can_evolve)
        raise ValueError(f"Unsupported PvPoke cup filterType: {ft!r}")

    def apply_cup_rules(
        self,
        universe: Sequence[Mapping[str, Any]],
        cup: Mapping[str, Any],
        *,
        league_cp: int = CP_CAP,
    ) -> List[Mapping[str, Any]]:
        """Apply current PvPoke include/exclude cup filters without ranking assumptions.

        Include filters are OR branches (for example an allowed type set OR explicit species
        exceptions). Exclude filters are also OR branches and are applied after inclusion. Rules
        carrying a `leagues` field only apply at the listed CP cap. Unknown filter types fail
        loudly so a new schema cannot silently produce the wrong candidate universe.
        """
        includes = [f for f in cup.get("include", []) if self._filter_applies(f, league_cp) and (f.get("values") or [])]
        excludes = [f for f in cup.get("exclude", []) if self._filter_applies(f, league_cp) and (f.get("values") or [])]
        out = []
        for p in universe:
            if includes and not any(self._filter_matches(p, f) for f in includes):
                continue
            if any(self._filter_matches(p, f) for f in excludes):
                continue
            out.append(p)
        return out

    def cup_by_name(self, name: str) -> Mapping[str, Any]:
        for cup in self.gm.get("cups", []):
            if cup.get("name") == name:
                return cup
        raise KeyError(f"Unknown cup {name!r}")

    def reference_stats(self, p: Mapping[str, Any]) -> ReferenceStats:
        spread = p.get("defaultIVs", {}).get("cp1500")
        if not spread or len(spread) != 4:
            raise ValueError(f"Missing cp1500 reference spread for {p.get('speciesId')}")
        level, ai, di, si = spread
        cpm = self.cpm(level)
        b = p["baseStats"]
        attack = (b["atk"] + ai) * cpm
        defense = (b["def"] + di) * cpm
        hp = floor((b["hp"] + si) * cpm)
        is_shadow = "shadow" in p.get("tags", [])
        effective_attack = attack * (SHADOW_ATTACK_MULTIPLIER if is_shadow else 1.0)
        effective_defense = defense * (SHADOW_DEFENSE_MULTIPLIER if is_shadow else 1.0)
        bulk = effective_defense * hp
        stat_product = attack * defense * hp
        cp = self.cp(p, level, (ai, di, si))
        return ReferenceStats(float(level), int(ai), int(di), int(si), attack, defense, hp,
                              effective_attack, effective_defense, bulk, stat_product, cp)

    def enumerate_movesets(self, p: Mapping[str, Any]) -> Iterator[Tuple[str, Tuple[str, ...]]]:
        fasts = tuple(p.get("fastMoves", []))
        charges = tuple(p.get("chargedMoves", []))
        if len(charges) >= 2:
            charge_sets = tuple(combinations(charges, 2))
        elif len(charges) == 1:
            charge_sets = ((charges[0],),)
        else:
            charge_sets = ()
        for fast in fasts:
            for charged in charge_sets:
                yield fast, tuple(charged)

    def enumeration_audit(self, universe: Sequence[Mapping[str, Any]]) -> EnumerationAudit:
        two = one = single_entries = 0
        extra = 0
        for p in universe:
            f = len(p.get("fastMoves", []))
            c = len(p.get("chargedMoves", []))
            if c >= 2:
                two += f * (c * (c - 1) // 2)
            elif c == 1:
                single_entries += 1
                one += f
            if p.get("extraChargedMoves"):
                extra += 1
        return EnumerationAudit(two, one, two + one, single_entries, extra)

    def _move(self, move_id: str) -> Mapping[str, Any]:
        try:
            return self.move_by_id[move_id]
        except KeyError:
            raise KeyError(f"Unresolved move {move_id}") from None

    @staticmethod
    def _is_guaranteed_effect(move: Mapping[str, Any]) -> bool:
        chance = move.get("buffApplyChance")
        if chance is None:
            return False
        try:
            return float(chance) >= 0.999999
        except (TypeError, ValueError):
            return False

    @staticmethod
    def _buff_vectors(move: Mapping[str, Any]) -> Tuple[Tuple[float, float], Tuple[float, float]]:
        def vec(key: str) -> Tuple[float, float]:
            value = move.get(key) or (0, 0)
            if len(value) != 2:
                raise ValueError("Malformed PvP move stat vector: " + key)
            return float(value[0]), float(value[1])
        legacy = vec("buffs")
        own, other = vec("buffsSelf"), vec("buffsOpponent")
        target = move.get("buffTarget")
        if target == "both":
            if own == (0, 0) and other == (0, 0) and legacy != (0, 0):
                raise ValueError("Ambiguous both-target stat vector")
            return own, other
        if target == "opponent":
            other = (other[0] + legacy[0], other[1] + legacy[1])
        else:
            own = (own[0] + legacy[0], own[1] + legacy[1])
        return own, other

    @staticmethod
    def _stab(types: Sequence[str], move_type: str) -> float:
        return STAB_MULTIPLIER if move_type in types else 1.0

    def derive_mechanical_record(
        self,
        p: Mapping[str, Any],
        fast_id: str,
        charged_ids: Sequence[str],
        search_tier: str = "active",
    ) -> MechanicalMovesetRecord:
        ref = self.reference_stats(p)
        types = tuple(t for t in p.get("types", []) if t and t != "none")
        fast = self._move(fast_id)
        charges = [self._move(x) for x in charged_ids]
        fast_turns = max(1, int(fast.get("turns") or 1))
        fast_power = float(fast.get("power") or 0)
        fast_energy = float(fast.get("energyGain") or 0)
        fast_dpt = fast_power / fast_turns
        fast_ept = fast_energy / fast_turns
        fast_score = ref.effective_attack * fast_dpt * self._stab(types, fast.get("type", "none"))

        reachable = [c for c in charges if float(c.get("energy") or 0) > 0 and fast_energy > 0]
        if reachable:
            cheapest = min(reachable, key=lambda c: (float(c.get("energy") or 999), -float(c.get("power") or 0)))
            cheapest_energy = int(cheapest.get("energy") or 0)
            first_fast_moves = ceil(cheapest_energy / fast_energy)
            first_turns = first_fast_moves * fast_turns
        else:
            cheapest_energy = 999
            first_fast_moves = 999
            first_turns = 999

        dpes = []
        charge_scores = []
        nuke_scores = []
        for c in charges:
            energy = float(c.get("energy") or 0)
            power = float(c.get("power") or 0)
            stab = self._stab(types, c.get("type", "none"))
            dpe = power / energy if energy > 0 else 0.0
            dpes.append(dpe)
            charge_scores.append(ref.effective_attack * dpe * stab)
            if energy <= 65 and power > 0:
                nuke_scores.append(ref.effective_attack * power * stab)
        best_dpe = max(dpes, default=0.0)
        charged_eff = max(charge_scores, default=0.0)
        nuke = max(nuke_scores, default=0.0)

        attack_types = [fast.get("type", "none")] + [c.get("type", "none") for c in charges]
        walls = neutral = superc = 0
        for defensive in DEFENSIVE_TYPE_COMBINATIONS:
            rels = [type_relation(t, defensive) for t in attack_types if t and t != "none"]
            if rels and all(x < 0 for x in rels):
                walls += 1
            if rels and any(x >= 0 for x in rels):
                neutral += 1
            if rels and any(x > 0 for x in rels):
                superc += 1
        denom = len(DEFENSIVE_TYPE_COMBINATIONS)

        guaranteed_debuff = False
        guaranteed_self_buff = False
        self_debuff = False
        for c in charges:
            if not self._is_guaranteed_effect(c):
                continue
            (own_atk, own_def), (opp_atk, opp_def) = self._buff_vectors(c)
            if opp_atk < 0 or opp_def < 0:
                guaranteed_debuff = True
            if own_atk > 0 or own_def > 0:
                guaranteed_self_buff = True
            if own_atk < 0 or own_def < 0:
                self_debuff = True

        energies = sorted(float(c.get("energy") or 999) for c in charges if float(c.get("energy") or 0) > 0)
        powers = sorted((float(c.get("power") or 0), float(c.get("energy") or 999)) for c in charges)
        bait_nuke = False
        if len(charges) >= 2 and energies:
            cheap = min(charges, key=lambda c: float(c.get("energy") or 999))
            expensive = max(charges, key=lambda c: (float(c.get("power") or 0), -float(c.get("energy") or 999)))
            bait_nuke = (
                float(cheap.get("energy") or 999) + 10 <= float(expensive.get("energy") or 0)
                and float(expensive.get("power") or 0) >= 80
                and fast_energy > 0
            )

        # Neutral throughput proxy: best neutral fast+charged cycle using reference effective Attack.
        # This is a direct mechanical rate, not a weighted ranking score.
        cycle_rates = []
        fast_stab = self._stab(types, fast.get("type", "none"))
        for c in reachable:
            energy = float(c.get("energy") or 0)
            n_fast = max(1, ceil(energy / fast_energy))
            turns = n_fast * fast_turns
            raw = ref.effective_attack * (
                n_fast * fast_power * fast_stab + float(c.get("power") or 0) * self._stab(types, c.get("type", "none"))
            )
            cycle_rates.append(raw / turns)
        neutral_throughput = max(cycle_rates, default=ref.effective_attack * fast_dpt * fast_stab)

        # Cash-out margin proxy: bulk available per turn needed to first meaningful charged pressure.
        cashout = ref.bulk_index / max(1, first_turns)
        # Farm-risk proxy: time-to-first-pressure divided by both bulk and immediate fast pressure.
        # This is intentionally distinct from cash-out margin: a bulky Pokemon that reaches a move
        # quickly can still be a poor farm target if its fast damage forces the opponent to respect
        # the remaining HP, while a low-pressure body can donate energy despite similar charge timing.
        farm_risk = max(1, first_turns) / max(1.0, ref.bulk_index * max(1.0, fast_score))
        # Static execution burden is deliberately narrow: long fast-move commitment, plus deterministic
        # self-debuff/bait geometry that creates extra sequencing demands. Contextual timing/CMP comes later.
        burden = float(fast_turns)
        if bait_nuke:
            burden += 1.0
        if self_debuff:
            burden += 1.0

        special = (
            p.get("speciesId") in DYNAMIC_SPECIES_IDS
            or bool(p.get("extraChargedMoves"))
            or p.get("speciesId") == "smeargle"
        )
        flags = []
        if p.get("extraChargedMoves"):
            flags.append("extra_charged_moves")
        if p.get("speciesId") in DYNAMIC_SPECIES_IDS:
            flags.append("dynamic_mechanics")
        if any(str(x).startswith("HIDDEN_POWER_") for x in p.get("fastMoves", [])):
            flags.append("fixed_hidden_power_variant")
        if "shadow" in p.get("tags", []):
            flags.append("shadow")

        key = f"{p['speciesId']}|{fast_id}|{'/'.join(charged_ids)}"
        return MechanicalMovesetRecord(
            key=key,
            species_id=p["speciesId"],
            species_name=p.get("speciesName", p["speciesId"]),
            types=types,
            fast_move=fast_id,
            charged_moves=tuple(charged_ids),
            tags=tuple(p.get("tags", [])),
            search_tier=search_tier,
            requires_state_simulator=special,
            reference=ref,
            fast_dpt=fast_dpt,
            fast_ept=fast_ept,
            fast_turns=fast_turns,
            fast_pressure_score=fast_score,
            first_pressure_turns=first_turns,
            first_pressure_fast_moves=first_fast_moves,
            cheapest_charge_energy=cheapest_energy,
            best_charge_dpe=best_dpe,
            charged_efficiency_score=charged_eff,
            nuke_threat_score=nuke,
            wall_fraction=walls / denom,
            neutral_or_better_fraction=neutral / denom,
            super_effective_fraction=superc / denom,
            bait_nuke_geometry=bait_nuke,
            guaranteed_opponent_debuff=guaranteed_debuff,
            guaranteed_self_buff=guaranteed_self_buff,
            self_debuff_present=self_debuff,
            move_type_count=len(set(t for t in attack_types if t and t != "none")),
            neutral_throughput_raw=neutral_throughput,
            cashout_margin_raw=cashout,
            farm_risk_raw=farm_risk,
            static_execution_burden_raw=burden,
            source_flags=tuple(flags),
        )

    @staticmethod
    def requires_state_route(p: Mapping[str, Any]) -> bool:
        sid = p.get("speciesId")
        return sid in DYNAMIC_SPECIES_IDS or bool(p.get("extraChargedMoves"))

    def partition_static_and_special(
        self, universe: Optional[Sequence[Mapping[str, Any]]] = None
    ) -> Tuple[List[Mapping[str, Any]], List[Mapping[str, Any]]]:
        """Split before generic moveset enumeration.

        This is especially important for Smeargle: its nominal Game Master pool represents copied
        move possibilities rather than a normal TM pool and can otherwise dominate the ordinary
        Cartesian search space with hundreds of thousands of meaningless generic records.
        """
        if universe is None:
            universe, _ = self.broad_gl_universe()
        static, special = [], []
        for p in universe:
            (special if self.requires_state_route(p) else static).append(p)
        return static, special

    def iter_mechanical_records(
        self,
        universe: Optional[Sequence[Mapping[str, Any]]] = None,
        *,
        static_only: bool = True,
    ) -> Iterator[MechanicalMovesetRecord]:
        if universe is None:
            universe, _ = self.broad_gl_universe()
        for p in universe:
            if static_only and self.requires_state_route(p):
                continue
            for fast, charged in self.enumerate_movesets(p):
                yield self.derive_mechanical_record(p, fast, charged)

    @staticmethod
    def calibrate_static_features(records: Sequence[MechanicalMovesetRecord]) -> StaticCalibration:
        """Build a species/form-balanced reference envelope.

        Calibration must not let a species with a huge legal move pool count hundreds of times
        more than a species with a compact pool. Each species/form therefore contributes one
        attainable envelope value per dimension: maximum neutral throughput/cash-out margin and
        minimum farm risk/execution burden. Individual candidate sets are then located against
        that species-balanced distribution.
        """
        by_species: Dict[str, Dict[str, float]] = {}
        for r in records:
            cur = by_species.get(r.species_id)
            if cur is None:
                by_species[r.species_id] = {
                    "neutral": r.neutral_throughput_raw,
                    "cash": r.cashout_margin_raw,
                    "farm": r.farm_risk_raw,
                    "execution": r.static_execution_burden_raw,
                }
                continue
            cur["neutral"] = max(cur["neutral"], r.neutral_throughput_raw)
            cur["cash"] = max(cur["cash"], r.cashout_margin_raw)
            cur["farm"] = min(cur["farm"], r.farm_risk_raw)
            cur["execution"] = min(cur["execution"], r.static_execution_burden_raw)
        vals = list(by_species.values())
        return StaticCalibration(
            neutral_pressure_sorted=tuple(sorted(x["neutral"] for x in vals)),
            cashout_margin_sorted=tuple(sorted(x["cash"] for x in vals)),
            farm_risk_sorted=tuple(sorted(x["farm"] for x in vals)),
            execution_burden_sorted=tuple(sorted(x["execution"] for x in vals)),
        )


def parse_cpms(pokemon_js: str) -> Tuple[float, ...]:
    match = re.search(r"var\s+cpms\s*=\s*\[([\s\S]*?)\];", pokemon_js)
    if not match:
        raise ValueError("Could not locate PvPoke CPM table")
    vals = []
    for token in match.group(1).split(","):
        token = token.strip()
        if token:
            vals.append(float(token))
    if not vals:
        raise ValueError("CPM table is empty")
    return tuple(vals)


def apply_static_context_to_candidate(record: MechanicalMovesetRecord, calibration: StaticCalibration) -> Dict[str, float]:
    """Return only context-safe static proxies supported without a team/opponent model.

    The remaining engine-standard fields (shared_fast_weakness_relief, zero_shield_value,
    shield_demand, alignment_dependence, useful_loss_value, bad_lead_recovery_value,
    counter_lure_fit, closer_counter_removal, timing_reliability, role_compression_value,
    role_redundancy, core_break_compression) require explicit battle/team/meta context and are
    intentionally omitted here. The search engine will defer rather than reward missing fields.
    """
    return calibration.normalized_static_features(record)
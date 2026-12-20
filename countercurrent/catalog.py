"""Mechanics catalog: unranked species/move discovery and explicit IV statistics.

Data is version-pinned PvPoke material. This module neither asserts availability
in the live game nor treats unobserved account ownership as false.
"""
from __future__ import annotations

from dataclasses import dataclass
from copy import deepcopy
from itertools import combinations
from heapq import merge
from math import floor, isfinite, sqrt
from pathlib import Path
import json

from .source_monitor import validate

_ROOT = Path(__file__).resolve().parent.parent
_CPM_REFERENCE = _ROOT / "data/reference/cpms_pvpoke.json"
_GM_REFERENCE = _ROOT / "data/pvpoke/gamemaster.json"


def charged_slot_combinations(pokemon, *, include_one=True):
    """All selectable slot sets, with acquisition-specific slot limits."""
    charged = sorted(set(pokemon['chargedMoves']))
    maximum = pokemon.get('maximumChargedSlots', 2)
    if type(maximum) is not int or maximum not in (1, 2):
        raise ValueError('Unsupported maximumChargedSlots')
    singles = ((m,) for m in charged) if include_one or maximum == 1 or len(charged) == 1 else ()
    pairs = combinations(charged, 2) if maximum == 2 else ()
    return merge(singles, pairs)


def slot_count(pokemon):
    n = len(set(pokemon['chargedMoves']))
    return len(set(pokemon['fastMoves'])) * (n + (n * (n - 1) // 2
        if pokemon.get('maximumChargedSlots', 2) == 2 else 0))


@dataclass(frozen=True)
class BattleStats:
    species_id: str
    level: float
    ivs: tuple[int, int, int]
    cp: int
    attack: float
    defense: float
    hp: int

    @property
    def stat_product(self) -> float:
        return self.attack * self.defense * self.hp


@dataclass(frozen=True)
class MoveSet:
    species_id: str
    fast_move: str
    charged_moves: tuple[str, ...]
    elite_moves: tuple[str, ...]
    legacy_moves: tuple[str, ...]
    dynamic_extra_moves: tuple[str, ...]
    form_change: bool
    source_released: bool
    # Does not assert cup legality, move possession, or live-game availability.


def load_reference_cpm(path: Path = _CPM_REFERENCE) -> tuple[float, ...]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    values = payload["values"]
    if payload.get("level_start") != 1 or payload.get("level_step") != .5:
        raise ValueError("Unsupported CP multiplier indexing")
    if not isinstance(values, list) or len(values) != 109:
        raise ValueError("Expected 109 CP multipliers covering half-levels 1 through 55")
    if any(type(v) not in (int, float) or not isfinite(v) or not 0 < v < 1 for v in values):
        raise ValueError("Invalid CP multiplier")
    if any(a >= b for a, b in zip(values, values[1:])):
        raise ValueError("Nonmonotonic CP multiplier table")
    return tuple(float(v) for v in values)


def _cpm_index(level: float, cpms: tuple[float, ...]) -> int:
    if not isinstance(level, (int, float)) or isinstance(level, bool):
        raise ValueError("Level must be numeric")
    if not 1 <= level <= (len(cpms) - 1) / 2 + 1:
        raise ValueError("Level must be finite and within the reference CPM table")
    offset = (level - 1) * 2
    idx = round(offset)
    if abs(offset - idx) > 1e-9:
        raise ValueError("Level must be on a half-level boundary")
    return idx


def cpm_for(level: float, cpms: tuple[float, ...]) -> float:
    return cpms[_cpm_index(level, cpms)]


def check_ivs(ivs: tuple[int, int, int]) -> None:
    if type(ivs) not in (list, tuple) or len(ivs) != 3 or any(
            type(x) is not int or x < 0 or x > 15 for x in ivs):
        raise ValueError("IVs must be exactly three integers in [0,15]")


def _stats_with_ivs(species, ivs):
    base = species["baseStats"]
    return base["atk"] + ivs[0], base["def"] + ivs[1], base["hp"] + ivs[2]


def _scaled_cp(cp_factor, mul):
    return max(10, floor(cp_factor * mul * mul / 10))


def battle_stats(species: dict, ivs: tuple[int, int, int], level: float,
                 cpms: tuple[float, ...]) -> BattleStats:
    check_ivs(ivs)
    index = _cpm_index(level, cpms)
    mul = cpms[index]
    atk, defense, stamina = _stats_with_ivs(species, ivs)
    cp = _scaled_cp(atk * sqrt(defense) * sqrt(stamina), mul)
    hp = max(10, floor(stamina * mul))
    return BattleStats(species["speciesId"], index / 2 + 1, tuple(ivs), cp,
                       atk * mul, defense * mul, hp)


def best_legal_level(species: dict, ivs: tuple[int, int, int],
                     cpms: tuple[float, ...], *, cp_cap: int = 1500,
                     max_level: float = 50.0, min_level: float | None = None
                     ) -> BattleStats | None:
    """Highest half-level not exceeding cap; None when even the floor exceeds it.

    This is a *stat calculation*, not an assertion the level is obtainable.
    Actual floor, XL availability, buddy boost and form legality remain separate.
    """
    check_ivs(ivs)
    if type(cp_cap) is not int or cp_cap < 10:
        raise ValueError("CP cap must be an integer at least 10")
    for endpoint in (max_level, min_level):
        if endpoint is not None and (type(endpoint) not in (int, float) or
                not 1 <= endpoint <= (len(cpms) - 1) / 2 + 1):
            raise ValueError("Level endpoints must be finite numbers within the CPM table")
    source_floor = float(species.get("levelFloor", 1))
    floor_level = source_floor if min_level is None else float(min_level)
    if floor_level < source_floor:
        raise ValueError(
            "Minimum level cannot override the species' source-defined level floor"
        )
    floor_idx = round((floor_level - 1) * 2)
    max_idx = round((max_level - 1) * 2)
    if abs((floor_level - 1) * 2 - floor_idx) > 1e-9 or abs((max_level - 1) * 2 - max_idx) > 1e-9:
        raise ValueError("Level endpoints must be half-levels")
    if floor_idx < 0 or max_idx >= len(cpms) or floor_idx > max_idx:
        raise ValueError("Invalid level bounds")
    # CP is nondecreasing with level. Compute only CP at intermediate
    # levels, then construct the full stats once for the chosen level.
    atk, defense, stamina = _stats_with_ivs(species, ivs)
    cp_factor = atk * sqrt(defense) * sqrt(stamina)
    best_idx = None
    low, high = floor_idx, max_idx
    while low <= high:
        middle = (low + high) // 2
        if _scaled_cp(cp_factor, cpms[middle]) <= cp_cap:
            best_idx = middle
            low = middle + 1
        else:
            high = middle - 1
    return battle_stats(species, ivs, best_idx / 2 + 1, cpms) if best_idx is not None else None


def representative_stats(species: dict, cpms: tuple[float, ...],
                         cap_key: str = "cp1500") -> BattleStats:
    """Use *published PvPoke reference IVs*, never label them as population averages."""
    ref = species.get("defaultIVs", {}).get(cap_key)
    if not isinstance(ref, list) or len(ref) != 4:
        raise ValueError(f"No usable {cap_key} reference spread: {species.get('speciesId')}")
    level, atk, defense, hp = ref
    return battle_stats(species, (atk, defense, hp), level, cpms)


class Catalog:
    """Exhaustive *source-declared* move options, without popularity filtering."""

    def __init__(self, raw: dict):
        validate(raw)
        self.raw = raw
        self.species = {p["speciesId"]: p for p in raw["pokemon"]}
        self.moves = {m["moveId"]: m for m in raw["moves"]}
        for pokemon in raw["pokemon"]:
            for key in ("fastMoves", "chargedMoves", "eliteMoves"):
                for move_id in pokemon.get(key, []):
                    if move_id not in self.moves:
                        raise ValueError(f"{pokemon['speciesId']} refers to unknown {move_id}")

    @classmethod
    def pinned(cls, path: Path = _GM_REFERENCE, *, source_only=False, season=None) -> "Catalog":
        """Default battle catalog includes separately reviewed retained options.

        ``source_only=True`` reproduces the exact upstream feed for source
        monitoring and historical review; it is not the complete battle pool.
        Custom source paths stay exact unless callers expand them deliberately.
        An explicit season applies its reviewed changes to the historical pin.
        """
        bundled = Path(path).resolve() == _GM_REFERENCE.resolve()
        if season is not None and (source_only or not bundled):
            raise ValueError("Season overlays require the bundled battle catalog")
        source_bytes = Path(path).read_bytes()
        raw = json.loads(source_bytes)
        if season is not None:
            from .season_overlay import apply_season_overlay
            raw = apply_season_overlay(raw, source_bytes, season)
        if not source_only and bundled:
            from .battle_catalog import _expand_owned_battle_catalog
            _expand_owned_battle_catalog(raw)
        return cls(raw)

    def snapshot(self) -> "Catalog":
        """Detach a run's source and lookup indexes from the caller's mutable data."""
        return Catalog(deepcopy(self.raw))

    def move_sets(self, species_id: str, *, source_released_only: bool = False,
                  include_one_charge_variants: bool = False
                  ) -> tuple[MoveSet, ...]:
        p = self.species[species_id]
        source_released = p.get("released") is True
        if source_released_only and not source_released:
            return ()
        fast = list(dict.fromkeys(p["fastMoves"]))
        elite = set(p.get("eliteMoves", ()))
        legacy = set(p.get("legacyMoves", ()))
        dynamic_extra = tuple(p.get("extraChargedMoves", ()))
        # Special mechanic attacks are not ordinary selectable charged slots.
        # They are exposed distinctly and require state-dependent legality.
        # Single-move sets are informational; a fully built PvP Pokémon normally uses two.
        charged_pairs = list(charged_slot_combinations(p, include_one=include_one_charge_variants))
        # A Pokémon can legally have only its first Charged Attack unlocked,
        # even if additional attacks are source-declared. The default keeps
        # historical two-slot move-set counts stable, while the unranked
        # source census enumerates both one-slot and two-slot alternatives.
        return tuple(
            MoveSet(species_id, f, pair,
                    tuple(m for m in (f, *pair) if m in elite),
                    tuple(m for m in (f, *pair) if m in legacy),
                    dynamic_extra, bool(p.get("formChange")),
                    source_released)
            for f in fast for pair in charged_pairs
        )

    def all_move_set_counts(self, *, source_released_only: bool = True) -> dict[str, int]:
        return {p: len(self.move_sets(p)) for p in self.species
                if not source_released_only or self.species[p].get("released") is True}

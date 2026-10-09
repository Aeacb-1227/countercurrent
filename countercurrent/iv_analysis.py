"""Exhaustive, transparent IV option analysis for one species/form.

Stat product describes bulk/attack tradeoffs. It is NOT a PvP win-rate model,
nor an ownership/IV rarity preselection filter for team discovery.
"""
from __future__ import annotations
from dataclasses import dataclass
from itertools import product

from .catalog import BattleStats, best_legal_level, check_ivs


@dataclass(frozen=True)
class IVSummary:
    species_id: str
    examined: int
    eligible: int
    minimum_ivs: tuple[int, int, int]
    cap: int
    max_level: float
    top_stat_product: BattleStats | None
    top_attack: BattleStats | None
    top_defense_hp: BattleStats | None
    top_n_by_stat_product: tuple[BattleStats, ...]


def iv_options(species: dict, cpms: tuple[float, ...], *, cp_cap: int = 1500,
               min_ivs: tuple[int, int, int] = (0, 0, 0),
               max_level: float = 50.0, min_level: float | None = None,
               top_n: int = 10, stat_cache=None) -> IVSummary:
    """Search *every* allowed IV triple, respecting the source level floor.

    `min_ivs` must be explicitly chosen for availability method (e.g. raids).
    Do not infer it from mythical/legendary status or generic `released` flags.
    """
    check_ivs(min_ivs)
    if type(top_n) is not int or not 1 <= top_n <= 4096:
        raise ValueError("top_n must be in [1,4096]")
    if stat_cache is None:
        scored = []
        examined = 0
        for ivs in product(*(range(min_iv, 16) for min_iv in min_ivs)):
            examined += 1
            result = best_legal_level(species, ivs, cpms, cp_cap=cp_cap,
                                      max_level=max_level, min_level=min_level)
            if result is not None:
                scored.append(result)
    else:
        from .stat_precompute import cached_legal_spreads
        partition, _ = stat_cache.get_or_compute(species, cpms, cp_cap=cp_cap,
                                                   max_level=max_level)
        scored = list(cached_legal_spreads(
            partition, species, cpms, cp_cap=cp_cap, max_level=max_level,
            min_ivs=min_ivs, min_level=min_level))
        examined = (16-min_ivs[0])*(16-min_ivs[1])*(16-min_ivs[2])
    if not scored:
        return IVSummary(species["speciesId"],examined,0,min_ivs,cp_cap,
                         max_level,None,None,None,())
    by_product = sorted(scored, key=lambda v: (-v.stat_product,-v.attack,
                                                -v.defense,-v.hp,v.ivs))
    by_attack = max(scored,key=lambda v:(v.attack,v.stat_product,v.defense,v.hp))
    by_bulk = max(scored,key=lambda v:(v.defense*v.hp,v.hp,v.defense))
    return IVSummary(species["speciesId"],examined,len(scored),min_ivs,cp_cap,
                     max_level,by_product[0],by_attack,by_bulk,
                     tuple(by_product[:top_n]))


def relative_stat_product(reference: BattleStats, best: BattleStats) -> float:
    if reference.species_id != best.species_id:
        raise ValueError("Stat product percentage requires the same species/form")
    if best.stat_product <= 0:
        raise ValueError("Invalid reference maximum")
    return 100.0 * reference.stat_product / best.stat_product

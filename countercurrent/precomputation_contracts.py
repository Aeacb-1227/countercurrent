"""Exhaustive *plan* for finite source computations, NOT executed cache.

No source form or ordinary source-declared moveset may silently disappear
from required coverage based on popularity, rarity or ownership.
"""
from __future__ import annotations
from dataclasses import dataclass
from hashlib import sha256
import json

IV_COMBINATIONS = 16 ** 3


@dataclass(frozen=True)
class SourceWork:
    species_id: str
    ordinary_slot_variants: int
    iv_spreads: int
    stat_level_cells: int
    special_review_required: bool


@dataclass(frozen=True)
class PrecomputationPlan:
    source_sha256: str
    status: str
    work: tuple[SourceWork, ...]
    total_ordinary_slot_variants: int
    total_iv_spreads: int
    total_stat_level_cells: int


def exhaustive_source_plan(catalog, *, maximum_level=50.0) -> PrecomputationPlan:
    """Enumerate every source form's ordinary slot count and every IV/level cell.

    Source-only; these cells have NOT been computed, benchmarked, nor certified
    against live legality. Full-team game trees cannot be exhaustively cached
    with bounded resources; those are separate, adaptive work.
    """
    if (type(maximum_level) not in (int, float) or
            not 1 <= maximum_level <= 55 or
            (maximum_level - 1) * 2 != int((maximum_level - 1) * 2)):
        raise ValueError("Maximum level must be a half-level in 1..55")
    rows = []
    for species_id, p in sorted(catalog.species.items()):
        floor = p.get("levelFloor", 1)
        if (type(floor) not in (int, float) or
                not 1 <= floor <= 55 or
                (floor - 1) * 2 != int((floor - 1) * 2)):
            raise ValueError("Unrecognized source level floor for " + species_id)
        if floor > maximum_level:
            level_cells = 0
        else:
            level_cells = int((maximum_level - floor) * 2) + 1
        fast = set(p["fastMoves"])
        charges = set(p["chargedMoves"])
        slots = len(fast) * (len(charges) + len(charges) * (len(charges) - 1) // 2)
        special = bool(p.get("formChange") or p.get("extraChargedMoves") or
                       any(catalog.moves[x].get("damageMethod") or
                           catalog.moves[x].get("isMegaMove")
                           for x in fast | charges))
        rows.append(SourceWork(species_id, slots, IV_COMBINATIONS,
                               level_cells * IV_COMBINATIONS, special))
    digest = sha256(json.dumps(catalog.raw,sort_keys=True,separators=(",",":"),
                   ensure_ascii=False).encode("utf-8")).hexdigest()
    return PrecomputationPlan(
        digest, "planned_not_executed_or_live_verified", tuple(rows),
        sum(x.ordinary_slot_variants for x in rows),
        sum(x.iv_spreads for x in rows),
        sum(x.stat_level_cells for x in rows))


def check_source_plan_coverage(plan: PrecomputationPlan, observed_rows) -> dict:
    """Audit a work-unit inventory, not computation correctness or completion.

    Each reported form must match all planned counts. Actual result caches will
    need separate integrity hashes, independent numeric parity and provenance.
    """
    expected = {x.species_id: x for x in plan.work}
    seen = {}
    for row in observed_rows:
        if not isinstance(row, SourceWork):
            raise ValueError("Invalid work-unit record")
        if row.species_id in seen:
            raise ValueError("Duplicate work-unit form")
        seen[row.species_id] = row
    missing = tuple(sorted(set(expected) - set(seen)))
    unexpected = tuple(sorted(set(seen) - set(expected)))
    mismatch = tuple(sorted(k for k in set(expected) & set(seen)
                            if expected[k] != seen[k]))
    totals_consistent = (
        plan.total_ordinary_slot_variants ==
            sum(row.ordinary_slot_variants for row in plan.work)
        and plan.total_iv_spreads == sum(row.iv_spreads for row in plan.work)
        and plan.total_stat_level_cells ==
            sum(row.stat_level_cells for row in plan.work)
        and len(expected) == len(plan.work)
        and plan.status == "planned_not_executed_or_live_verified"
    )
    return {"complete_work_unit_inventory":
                bool(totals_consistent and not (missing or unexpected or mismatch)),
            "plan_header_consistent":totals_consistent,
            "missing_forms":missing,"unexpected_forms":unexpected,
            "mismatched_forms":mismatch,
            "status":"inventory_check_only_not_precomputed_values"}

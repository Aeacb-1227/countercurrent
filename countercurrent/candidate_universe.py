"""Roster-blind census of EVERY source-declared Pokémon and ordinary move slot.

This is a discovery inventory, NOT a list of legal, obtainable or competitive
species. A third-party source-release flag is reported, never used as an
eligibility filter. It contains no owner collection fields, IV preferences,
species popularity, simulator wins, scores, or strategic rankings.
"""
from __future__ import annotations

from dataclasses import asdict
from hashlib import sha256
import json

from .catalog import Catalog


def source_candidate_census(catalog: Catalog, *,
                            species_id: str | None = None,
                            summary_only: bool = False,
                            list_sets: bool = False) -> dict:
    """Enumerate all form IDs and both possible charged-slot counts, unranked.

    O(species + source move pools) for counts. Materialize individual move
    combinations only when a particular species/form is explicitly requested.
    No current format, release, move accessibility or specimen verification
    is available at this stage.
    """
    if species_id is not None and species_id not in catalog.species:
        raise ValueError("Unknown source-declared species/form: " + species_id)
    if list_sets and (species_id is None or summary_only):
        raise ValueError("Listing sets requires --species without --summary-only")
    rows = []
    totals = {
        "species_and_form_entries": 0,
        "source_released_flag_true": 0,
        "source_released_flag_false": 0,
        "entries_with_no_declared_normal_set": 0,
        "entries_requiring_special_mechanics_review": 0,
        "one_charge_slot_candidates": 0,
        "two_charge_slot_candidates": 0,
        "all_source_declared_slot_candidates": 0,
    }
    for sid, pokemon in sorted(catalog.species.items()):
        fast = tuple(dict.fromkeys(pokemon["fastMoves"]))
        charged = tuple(dict.fromkeys(pokemon["chargedMoves"]))
        one = len(fast) * len(charged)
        two = (len(fast) * len(charged) * (len(charged) - 1) // 2
               if pokemon.get('maximumChargedSlots', 2) == 2 else 0)
        flagged_moves = sorted(
            mid for mid in set((*fast, *charged))
            if catalog.moves[mid].get("damageMethod")
            or catalog.moves[mid].get("isMegaMove")
        )
        dynamic = bool(pokemon.get("formChange")
                       or pokemon.get("extraChargedMoves")
                       or flagged_moves)
        totals["species_and_form_entries"] += 1
        totals["source_released_flag_true" if pokemon["released"]
               else "source_released_flag_false"] += 1
        totals["entries_with_no_declared_normal_set"] += int(one + two == 0)
        totals["entries_requiring_special_mechanics_review"] += int(dynamic)
        totals["one_charge_slot_candidates"] += one
        totals["two_charge_slot_candidates"] += two
        totals["all_source_declared_slot_candidates"] += one + two
        if not summary_only and (species_id is None or sid == species_id):
            rows.append({
                "species_id": sid,
                "source_release_flag": pokemon["released"],
                "declared_fast_move_count": len(fast),
                "declared_charged_move_count": len(charged),
                "one_charge_slot_candidates": one,
                "two_charge_slot_candidates": two,
                "special_mechanics_review_required": dynamic,
                "nonordinary_source_move_ids": flagged_moves,
                "source_extra_charged_move_ids": list(pokemon.get("extraChargedMoves",())),
                "source_form_change_flag": bool(pokemon.get("formChange")),
                "active_game_legality": "not_independently_verified",
                "move_accessibility": "not_independently_verified",
            })
    digest = sha256(json.dumps(catalog.raw, sort_keys=True,
                separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()
    result = {
        "status": "unranked_source_candidate_census_only",
        "source_timestamp": catalog.raw.get("timestamp"),
        "canonical_source_sha256": digest,
        "source_species_scanned": totals["species_and_form_entries"],
        "totals": totals,
        "listed_species": rows,
        "strategic_rankings": [],
        "build_priorities": [],
        "warning": (
            "Every source-declared species/form is counted including entries flagged "
            "unreleased. One- and two-charged-slot move combinations are hypothetical "
            "source possibilities, NOT independently verified release, live cup "
            "eligibility, move access, current mechanics, ownership or team performance. "
            "No Pokémon is selected or ranked."
        ),
    }
    if list_sets:
        result["listed_move_sets"] = [
            asdict(item) for item in catalog.move_sets(
                species_id, include_one_charge_variants=True)
        ]
    return result

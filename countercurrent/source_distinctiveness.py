"""Typing and exact-loadout overlap across the pinned catalog, without battles.

Few source users do not imply low observed usage, viability, or live legality.
This query never alters the optimizer's eligible candidate universe.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
from itertools import combinations
import json

from .catalog import Catalog
from .trait_index import SPECIAL_STATE_FORMS, TYPES
from research_engine.battle_state_core import type_effectiveness


def source_distinctiveness(catalog: Catalog, *, species_id: str | None = None,
                           fast_move: str | None = None,
                           charged_moves: list[str] | None = None,
                           include_peer_ids: bool = False) -> dict:
    """Complete typing census or all ordinary declared loadouts for one form.

Counts use distinct Pokédex numbers as well as form IDs, so shadow/costume
copies cannot inflate the species denominator. Regional forms remain listed.
Two scopes are reported side by side, without changing global eligibility.
"""
    if type(include_peer_ids) is not bool:
        raise ValueError("include_peer_ids must be boolean")
    if species_id is not None and (type(species_id) is not str or
                                  species_id not in catalog.species):
        raise ValueError("Unknown exact source species/form ID")
    if species_id is None and (fast_move is not None or charged_moves is not None):
        raise ValueError("Move selectors require an exact species/form ID")
    if fast_move is not None and (type(fast_move) is not str or
            fast_move not in catalog.species[species_id]["fastMoves"]):
        raise ValueError("Fast Attack is not declared for this source form")
    if charged_moves is not None and (
            type(charged_moves) is not list or not 1 <= len(charged_moves) <= 2 or
            any(type(x) is not str or x not in catalog.species[species_id]["chargedMoves"]
                for x in charged_moves) or len(set(charged_moves)) != len(charged_moves)):
        raise ValueError("Charged Attacks must be one or two distinct declared source IDs")

    scopes = {
        "all_source": set(catalog.species),
        "source_released_nonmega": {
            sid for sid, p in catalog.species.items()
            if p.get("released") is True and "mega" not in p.get("tags", ())},
    }
    typed: dict[tuple, set[str]] = {}
    fast_users: dict[str, set[str]] = {}
    charge_users: dict[str, set[str]] = {}
    for sid, p in catalog.species.items():
        key = tuple(sorted(t for t in p["types"] if t != "none"))
        typed.setdefault(key, set()).add(sid)
        for move in p["fastMoves"]:
            fast_users.setdefault(move, set()).add(sid)
        for move in p["chargedMoves"]:
            charge_users.setdefault(move, set()).add(sid)

    def peers(ids):
        result = {}
        for name, scope in scopes.items():
            forms = sorted(ids & scope)
            dex = sorted({catalog.species[sid]["dex"] for sid in forms})
            result[name] = {"distinct_pokedex_species_count": len(dex),
                            "form_count": len(forms)}
            if include_peer_ids:
                result[name]["form_ids"] = forms
        return result

    def typing_row(key, ids):
        return {"types": list(key), "users": peers(ids)}

    digest = sha256(json.dumps(catalog.raw, sort_keys=True, separators=(",", ":"),
                              ensure_ascii=False).encode("utf-8")).hexdigest()
    output = {
        "status": "source_overlap_only_not_viability_or_observed_usage",
        "source_timestamp": catalog.raw.get("timestamp"),
        "canonical_source_sha256": digest,
        "comparison_scopes": {
            name: {"form_count": len(ids), "distinct_pokedex_species_count": len(
                {catalog.species[sid]["dex"] for sid in ids})}
            for name, ids in scopes.items()},
        "counting_unit": "distinct_pokedex_number_with_form_counts_also_reported",
        "peer_form_ids_included": include_peer_ids,
        "optimizer_eligibility_changed": False,
        "battles_run": 0,
        "live_legality_independently_verified": False,
        "observed_usage_evidence_used": False,
        "warning": ("Source release flags are not independent availability/format evidence. "
                    "Small sharing counts describe source overlap only. Full teams, moves, "
                    "order and policies require battle testing; untested combinations remain unknown. "
                    "Special/dynamic attacks are disclosed separately from ordinary slots."),
    }
    if species_id is None:
        output["typing_groups"] = [typing_row(key, ids)
                                   for key, ids in sorted(typed.items())]
        output["typing_census_complete"] = True
        return output

    p = catalog.species[species_id]
    key = tuple(sorted(t for t in p["types"] if t != "none"))
    output["species"] = {
        "species_id": species_id, "name": p.get("speciesName", species_id),
        "dex": p["dex"], "source_release_flag": p.get("released"),
        "source_tags": list(p.get("tags", ())),
        "typing": typing_row(key, typed[key]),
        "defensive_multipliers": {
            t: round(type_effectiveness(t, key), 6) for t in TYPES},
        "source_extra_charged_moves": list(p.get("extraChargedMoves", ())),
        "special_mechanics_review_required": bool(
            species_id in SPECIAL_STATE_FORMS or p.get("formChange") or
            p.get("extraChargedMoves")),
    }
    fasts = [fast_move] if fast_move is not None else sorted(set(p["fastMoves"]))
    charges = sorted(set(p["chargedMoves"]))
    set_count = (1 if charged_moves is not None else len(charges)
                 if p.get('maximumChargedSlots',2)==1 else len(charges) * (len(charges) + 1) // 2)
    if len(fasts) * set_count > 200:
        raise ValueError("Selected loadout space exceeds 200; specify --fast and/or --charged IDs")
    from .catalog import charged_slot_combinations
    if charged_moves is not None and len(charged_moves)>p.get('maximumChargedSlots',2):
        raise ValueError('This form cannot equip a second Charged Attack')
    sets = ([tuple(sorted(charged_moves))] if charged_moves is not None else
            list(charged_slot_combinations(p)))
    elite, legacy = set(p.get("eliteMoves", ())), set(p.get("legacyMoves", ()))
    rows = []
    for fast in fasts:
        for charged in sets:
            users = fast_users[fast].copy()
            for move in charged:
                users &= charge_users[move]
            chosen = (fast, *charged)
            rows.append({"species_id": species_id, "fast_move": fast,
                         "charged_moves": list(charged), "users": peers(users),
                         "elite_source_moves": sorted(set(chosen) & elite),
                         "legacy_source_moves": sorted(set(chosen) & legacy),
                         "nonordinary_source_moves": sorted(
                             m for m in chosen if catalog.moves[m].get("damageMethod") or
                             catalog.moves[m].get("isMegaMove")),
                         "source_moves_currently_accessible": "not_independently_verified"})
    output["loadouts"] = rows
    output["declared_loadouts_returned"] = len(rows)
    output["all_declared_one_and_two_charge_loadouts_returned"] = (
        fast_move is None and charged_moves is None)
    return output


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Source typing and exact-loadout overlap; no battles")
    parser.add_argument("--species", help="Exact source form ID; omit for the complete typing census")
    parser.add_argument("--fast", help="Optional exact Fast Attack ID for the selected form")
    parser.add_argument("--charged", action="append", help="Repeat for one or two exact Charged Attack IDs")
    parser.add_argument("--include-peer-ids", action="store_true", help="Include every matching form ID; counts are always complete")
    args = parser.parse_args(argv)
    try:
        output = source_distinctiveness(Catalog.pinned(), species_id=args.species,
                                        fast_move=args.fast, charged_moves=args.charged,
                                        include_peer_ids=args.include_peer_ids)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(output, indent=2, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Exact-loadout mechanical tradeoff comparison, without subjective ranks.

A future phone/desktop UI can say "If I replace Rock Tomb with Rock Slide,
which concrete pressure/debuff tags disappear?" without implying the new set
wins more often, without an owned roster, and without unverified 3v3 outcomes.
"""
from __future__ import annotations

import argparse
import json

from .catalog import Catalog, load_reference_cpm
from .trait_index import _source_hash, loadout_traits, species_traits


def _choice(row: dict) -> tuple[str, tuple[str, ...]]:
    if type(row) is not dict or set(row) != {"fast_move", "charged_moves"}:
        raise ValueError("Loadout must specify only fast_move and charged_moves")
    fast, charged = row["fast_move"], row["charged_moves"]
    if (type(fast) is not str or not fast.strip() or type(charged) is not list
            or not 1 <= len(charged) <= 2 or
            any(type(x) is not str or not x.strip() for x in charged) or
            len(set(charged)) != len(charged)):
        raise ValueError("Exact one- or two-charge source loadout required")
    return fast, tuple(sorted(charged))


def _delta(left, right):
    """Computable movement, not improvement/worsening.

    Null means the attack timing is mechanically undefined rather than
    'infinite' or equal to zero.
    """
    if left is None or right is None:
        return None
    return round(right - left, 6)


def compare_loadouts(catalog: Catalog, payload: dict) -> dict:
    if (type(payload) is not dict or
            set(payload) != {"species_id", "left", "right"} or
            type(payload["species_id"]) is not str or
            not payload["species_id"].strip()):
        raise ValueError("Exactly species_id, left and right loadouts are required")
    species_id = payload["species_id"]
    if species_id not in catalog.species:
        raise ValueError("Unknown pinned source species/form " + species_id)
    left_fast, left_charged = _choice(payload["left"])
    right_fast, right_charged = _choice(payload["right"])
    if (left_fast, left_charged) == (right_fast, right_charged):
        raise ValueError("Two identical loadouts have no tradeoff to compare")
    p = catalog.species[species_id]
    common_species = species_traits(catalog, p, load_reference_cpm())
    left = loadout_traits(catalog, p, left_fast, left_charged, common_species)
    right = loadout_traits(catalog, p, right_fast, right_charged, common_species)
    old, new = set(left["traits"]), set(right["traits"])
    lm, rm = left["metrics"], right["metrics"]
    comparable = {
        key: {
            "left": lm[key], "right": rm[key],
            "delta_right_minus_left": _delta(lm[key], rm[key]),
        }
        for key in (
            "fast_turns", "fast_energy_per_turn",
            "fast_base_damage_per_turn", "first_charge_turns",
            "neutral_or_better_type_profile_fraction",
            "all_attacks_resisted_type_profile_fraction",
        )
    }
    return {
        "status": "two_source_loadouts_mechanical_difference_not_matchup_prediction",
        "species_id": species_id,
        "canonical_source_sha256": _source_hash(catalog),
        "source_release_flag": p.get("released"),
        "species_traits_shared_between_loadouts": common_species["traits"],
        "reference_species_stats_ivs_not_owned": common_species["reference_cp1500"],
        "left": left,
        "right": right,
        "gained_move_specific_traits_with_right": sorted(new - old),
        "lost_move_specific_traits_with_right": sorted(old - new),
        "unchanged_move_specific_traits": sorted(new & old),
        "metric_deltas_descriptive_only": comparable,
        "risk_and_benefit_not_reduced_to_one_score": True,
        "owner_roster_accessed": False,
        "live_format_and_move_access_unverified": True,
        "full_3v3_matchups_ran": False,
        "strategic_ranking_available": False,
        "note": ("Shared typing and reference-IV species traits do not change "
                 "when moves change. Positive and negative move traits can "
                 "appear in either set. No trait delta alone establishes a "
                 "superior team or an obtainable equipped specimen."),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Compare two exact source-declared movesets on the same species")
    parser.add_argument("--request", required=True,
                        help="JSON file with species_id, left and right movesets")
    args = parser.parse_args(argv)
    with open(args.request, encoding="utf-8") as f:
        obj = json.load(f)
    print(json.dumps(compare_loadouts(Catalog.pinned(), obj),
                     indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

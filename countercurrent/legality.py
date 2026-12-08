"""Source-declared release and move filter for team search.

The only release fact this module uses is the boolean ``released`` field on
the pinned PvPoke Game Master, plus that snapshot's declared move lists.
It does not query Niantic, invent obtainability, or treat other source lists
as legality. See docs/RELEASE_LEGALITY.md.
"""
from __future__ import annotations

from .experiment_cache import digest

MODES = ("source_released", "source_all")
_UNRELEASED = "source_unreleased_under_selected_eligibility"
_MISSING_FLAG = "source_release_flag_missing_or_not_boolean"


def modeled_acquisition_minima(pokemon, mode):
    """Apply independently reviewed exact-form floors to released-format models."""
    level = float(pokemon.get("levelFloor", 1))
    if mode == "source_released" and pokemon["speciesId"] == "mew":
        # Both released variants come from level-15 research and cannot be
        # traded for a reroll. See the acquisition evidence in the end-to-end audit.
        return max(level, 15.0), (10, 10, 10)
    return level, (0, 0, 0)


def form_admitted(pokemon, mode):
    """Decide whether one source form may enter the selected eligibility mode.

    A missing or non-boolean flag is excluded in every mode. ``source_all``
    keeps a false flag and labels it as explicit research.
    """
    if type(mode) is not str or mode not in MODES:
        raise ValueError("eligibility_mode must be source_released or explicit source_all research")
    flag = pokemon.get("released")
    if type(flag) is not bool:
        return False, _MISSING_FLAG
    if mode == "source_all":
        return True, "explicit_source_all_research"
    if flag:
        return True, "source_released_flag_true"
    return False, _UNRELEASED


def move_access(pokemon, move_id, slot):
    """Classify one move from the form's declared lists.

    Presence in ``fastMoves`` or ``chargedMoves`` admits the move. ``eliteMoves``
    and ``legacyMoves`` add access classes. They do not remove the move, and
    they do not establish current TM, Elite TM, or event access.
    """
    if slot not in ("fast", "charged"):
        raise ValueError("Move slot must be fast or charged")
    key = "fastMoves" if slot == "fast" else "chargedMoves"
    declared = pokemon.get(key)
    listed = type(declared) is list and type(move_id) is str and move_id in declared
    classes = []
    if listed and type(move_id) is str:
        if move_id in pokemon.get('historicalAccess', {}):
            classes.append(pokemon['historicalAccess'][move_id]['access'])
        if move_id in set(pokemon.get("eliteMoves") or ()):
            classes.append("source_elite")
        if move_id in set(pokemon.get("legacyMoves") or ()):
            classes.append("source_legacy")
        if not classes:
            classes.append("source_declared_slot")
    return {
        "move_id": move_id,
        "slot": slot,
        "admitted": listed,
        "reason": "listed_in_source_move_pool" if listed else "not_in_source_declared_move_list",
        "access_classes": classes,
        "current_obtainability_verified": False,
        **({'historical_access': pokemon['historicalAccess'][move_id]}
           if listed and move_id in pokemon.get('historicalAccess', {}) else {}),
    }


def team_source_legality(catalog, team, mode):
    """Per-member citation of the decision that admitted a tested team."""
    rows = []
    for build in team:
        pokemon = catalog.species[build.species_id]
        admitted, reason = form_admitted(pokemon, mode)
        flag = pokemon.get("released")
        rows.append({
            "species_id": build.species_id,
            "admitted_for_mode": admitted,
            "reason": reason,
            "source_release_flag": flag if type(flag) is bool else None,
            **({'upstream_source_release_flag':pokemon['sourceReleasedFlag'],
                'release_evidence':pokemon['releaseEvidence']}
               if 'sourceReleasedFlag' in pokemon else {}),
            "moves": [move_access(pokemon, build.fast_move, "fast"),
                      *[move_access(pokemon, move, "charged") for move in build.charged_moves]],
            "live_legality_verified": False,
        })
    return rows


def _catalog_sha256(catalog):
    cached = getattr(catalog, "_raw_sha256", None)
    if cached is None or cached[0] is not catalog.raw:
        catalog._raw_sha256 = (catalog.raw, digest(catalog.raw))
    return catalog._raw_sha256[1]


def release_manifest(catalog, mode):
    """Cite the snapshot that supplied the release flags and move lists."""
    if type(mode) is not str or mode not in MODES:
        raise ValueError("eligibility_mode must be source_released or explicit source_all research")
    true_flags = false_flags = missing_flags = 0
    for pokemon in catalog.species.values():
        flag = pokemon.get("released")
        if flag is True:
            true_flags += 1
        elif flag is False:
            false_flags += 1
        else:
            missing_flags += 1
    timestamp = catalog.raw.get("timestamp")
    if type(timestamp) is not str or not timestamp.strip():
        timestamp = None
    return {
        "schema_version": 1,
        "filter_id": ("pinned_pvpoke_released_boolean_v1" if mode == "source_released"
                      else "explicit_source_all_research_v1"),
        "eligibility_mode": mode,
        "citation": {
            "publisher": "PvPoke",
            "work": "Game Master",
            "local_path": "data/pvpoke/gamemaster.json",
            "upstream_url": "https://github.com/pvpoke/pvpoke/blob/master/src/data/gamemaster.min.json",
            "license": "MIT; see third_party/PVPOKE_LICENSE.txt",
            "upstream_timestamp": timestamp,
            "catalog_sha256": _catalog_sha256(catalog),
            "fields": {
                "form_release": "pokemon[].released",
                "fast_moves": "pokemon[].fastMoves",
                "charged_moves": "pokemon[].chargedMoves",
                "elite_moves": "pokemon[].eliteMoves",
                "legacy_moves": "pokemon[].legacyMoves",
            },
        },
        "counts": {
            "source_forms": len(catalog.species),
            "source_release_flag_true": true_flags,
            "source_release_flag_false": false_flags,
            "source_release_flag_not_boolean": missing_flags,
        },
        "unused_source_fields": [
            "greatLeagueIneligible is a PvPoke ranking list. This filter does not apply it; several listed forms can fall under 1500 CP in the stat model.",
            "pokemon.tags teambuilderexclude is a source team-builder duplicate-size control, not a release flag.",
            "cups include/exclude entries are source filter hypotheses, not the active GBL rotation.",
            "moves[].unlisted hides a move from a generic dropdown. A move still listed on a form stays admitted.",
        ],
        "move_policy": (
            "A move is admitted when the form's fastMoves or chargedMoves list contains it. "
            "eliteMoves and legacyMoves are source access classes on that same list. "
            "Current TM, Elite TM, legacy, and event access are unverified."
        ),
        "live_legality_verified": False,
        "independent_corroboration": None,
        "obtainable_equipment_verified": False,
        "battle_catalog_supplement": catalog.raw.get('battle_catalog'),
        **({"season_overlay": catalog.raw["season_overlay"]} if "season_overlay" in catalog.raw else {}),
        "uncertainty": (
            "Release status is PvPoke's pokemon.released boolean on this pinned snapshot. "
            "The upstream_timestamp is the snapshot's own timestamp. "
            "No Niantic query, independent corroboration, expiration, promotion, or rollback manifest is attached. "
            "A false flag excludes the form from default recommendations. "
            "Explicit source_all research keeps that form and labels the flag."
        ),
    }

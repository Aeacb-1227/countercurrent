"""Dashboard catalog: reviewed season overlay plus a fail-closed live overlay.

The November pin stays the historical default for CLI reproducibility. The
published dashboard loads the current Daydream season catalog, then applies a
saved live overlay of newly released species, moves, and Mega+ pieces.
Unreleased previews, dated holds, and costume ranking duplicates stay out.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import date, datetime, timezone
from hashlib import sha256
import json
from pathlib import Path

from .battle_catalog import _expand_owned_battle_catalog
from .catalog import Catalog, _GM_REFERENCE
from .season_overlay import DAYDREAM_DESTINATIONS, apply_season_overlay
from .source_monitor import UPSTREAM, fetch_json, validate

OVERLAY_KEY = "catalog_overlay"
# Official ship dates for preview rows that PvPoke may mark released early.
SPECIES_HOLDS = {
    "froslass_mega": date(2027, 1, 9),
    "silvally": date(2027, 2, 1),
}
MOVE_HOLDS = {
    "ARMOR_CANNON": date(2027, 1, 16),
    "BITTER_BLADE": date(2027, 1, 16),
    "MULTI_ATTACK": date(2027, 2, 1),
}
_SILVALLY_PREFIX = "silvally"


def _held(holds, key, today):
    until = holds.get(key)
    return until is not None and today < until


def _duplicate(pokemon):
    return any(str(tag).startswith("duplicate") for tag in pokemon.get("tags") or ())


def _held_species(species_id, today):
    if _held(SPECIES_HOLDS, species_id, today):
        return True
    return species_id == _SILVALLY_PREFIX or species_id.startswith(_SILVALLY_PREFIX + "_") and today < SPECIES_HOLDS["silvally"]


def _move_ids(pokemon):
    ids = []
    for key in ("fastMoves", "chargedMoves", "eliteMoves", "legacyMoves", "extraChargedMoves"):
        ids.extend(pokemon.get(key) or ())
    return ids


def dashboard_base_raw():
    source_bytes = Path(_GM_REFERENCE).read_bytes()
    raw = json.loads(source_bytes)
    raw = apply_season_overlay(raw, source_bytes, DAYDREAM_DESTINATIONS)
    return raw, source_bytes


def catalog_from_raw(raw):
    data = deepcopy(raw)
    data.pop("battle_catalog", None)
    data["pokemon"] = [p for p in data["pokemon"] if not str(p.get("speciesId", "")).endswith("_purified")]
    _expand_owned_battle_catalog(data)
    return Catalog(data)


def load_dashboard_catalog(overlay=None):
    raw, _ = dashboard_base_raw()
    if overlay:
        apply_live_overlay(raw, overlay)
    return catalog_from_raw(raw)


def validate_overlay(overlay):
    if type(overlay) is not dict or overlay.get("schema_version") != 1:
        raise ValueError("Unknown live catalog overlay schema")
    for field in ("species_added", "moves_added", "species_released", "held_species", "held_moves"):
        if type(overlay.get(field)) is not list:
            raise ValueError("Live catalog overlay is missing " + field)
    for field in ("learnset_additions", "mega_plus"):
        if type(overlay.get(field)) is not dict:
            raise ValueError("Live catalog overlay is missing " + field)
    if type(overlay.get("sha256")) is not str or len(overlay["sha256"]) != 64:
        raise ValueError("Live catalog overlay requires a SHA-256")
    return overlay


def apply_live_overlay(raw, overlay):
    overlay = validate_overlay(overlay)
    moves = {move["moveId"]: move for move in raw["moves"]}
    forms = {form["speciesId"]: form for form in raw["pokemon"]}
    for move in overlay["moves_added"]:
        move_id = move.get("moveId")
        if type(move_id) is not str or not move_id:
            raise ValueError("Live overlay move is missing an identifier")
        if move_id in moves and moves[move_id] != move:
            raise ValueError("Live overlay move conflicts with the current catalog: " + move_id)
        if move_id not in moves:
            raw["moves"].append(deepcopy(move))
            moves[move_id] = move
    for species_id in overlay["species_released"]:
        if species_id not in forms:
            raise ValueError("Live overlay released an unknown species: " + species_id)
        forms[species_id]["released"] = True
    for pokemon in overlay["species_added"]:
        species_id = pokemon.get("speciesId")
        if type(species_id) is not str or not species_id:
            raise ValueError("Live overlay species is missing an identifier")
        if species_id in forms:
            raise ValueError("Live overlay species already exists: " + species_id)
        raw["pokemon"].append(deepcopy(pokemon))
        forms[species_id] = raw["pokemon"][-1]
    for species_id, slots in overlay["learnset_additions"].items():
        if species_id not in forms:
            raise ValueError("Live overlay learnset species is missing: " + species_id)
        form = forms[species_id]
        for slot, added in slots.items():
            if slot not in ("fastMoves", "chargedMoves") or type(added) is not list:
                raise ValueError("Invalid live overlay learnset for " + species_id)
            for move_id in added:
                if move_id not in moves:
                    raise ValueError(f"Live overlay learnset refers to unknown {move_id}")
                if move_id not in form[slot]:
                    form[slot].append(move_id)
    for species_id, changes in overlay["mega_plus"].items():
        if species_id not in forms:
            raise ValueError("Live overlay Mega+ species is missing: " + species_id)
        form = forms[species_id]
        tags = list(form.get("tags") or ())
        for tag in changes.get("tags") or ():
            if tag not in tags:
                tags.append(tag)
        form["tags"] = tags
        extra = list(form.get("extraChargedMoves") or ())
        for move_id in changes.get("extraChargedMoves") or ():
            if move_id not in moves:
                raise ValueError(f"Live overlay Mega+ refers to unknown {move_id}")
            if move_id not in extra:
                extra.append(move_id)
        if extra:
            form["extraChargedMoves"] = extra
    raw["live_overlay"] = {
        "schema_version": 1,
        "sha256": overlay["sha256"],
        "upstream_timestamp": overlay.get("upstream_timestamp"),
        "fetched_at": overlay.get("fetched_at"),
        "source": overlay.get("source", UPSTREAM),
    }
    return raw


def build_live_overlay(current_raw, live, live_bytes, *, today=None):
    today = today or date.today()
    validate(live)
    current_species = {row["speciesId"]: row for row in current_raw["pokemon"]
                       if not str(row.get("speciesId", "")).endswith("_purified")}
    current_moves = {row["moveId"]: row for row in current_raw["moves"]}
    live_species = {row["speciesId"]: row for row in live["pokemon"]}
    live_moves = {row["moveId"]: row for row in live["moves"]}

    held_species = sorted(
        sid for sid, row in live_species.items()
        if _held_species(sid, today) or _duplicate(row)
    )
    held_moves = sorted(mid for mid in live_moves if _held(MOVE_HOLDS, mid, today))

    allowed_species = {
        sid: row for sid, row in live_species.items()
        if sid not in held_species and row.get("released") is True
    }
    referenced_moves = set()
    for row in allowed_species.values():
        referenced_moves.update(_move_ids(row))

    moves_added = []
    for move_id, move in live_moves.items():
        if move_id in current_moves or move_id in held_moves:
            continue
        if move_id not in referenced_moves:
            continue
        moves_added.append(deepcopy(move))

    species_added = []
    species_released = []
    learnset_additions = {}
    mega_plus = {}
    known_moves = set(current_moves) | {move["moveId"] for move in moves_added}

    for species_id, live_row in allowed_species.items():
        current = current_species.get(species_id)
        if current is None:
            added = deepcopy(live_row)
            for key in ("fastMoves", "chargedMoves", "eliteMoves", "legacyMoves", "extraChargedMoves"):
                if key in added:
                    added[key] = [mid for mid in added[key] if mid in known_moves and mid not in held_moves]
            if not added.get("fastMoves") or not added.get("chargedMoves"):
                continue
            species_added.append(added)
            continue
        if current.get("released") is not True and live_row.get("released") is True:
            species_released.append(species_id)
        slots = {}
        for slot in ("fastMoves", "chargedMoves"):
            extra = [mid for mid in live_row.get(slot) or ()
                     if mid not in (current.get(slot) or ()) and mid in known_moves and mid not in held_moves]
            if extra:
                slots[slot] = extra
        if slots:
            learnset_additions[species_id] = slots
        live_extra = [mid for mid in live_row.get("extraChargedMoves") or ()
                      if mid in known_moves and mid not in held_moves]
        live_tags = [tag for tag in live_row.get("tags") or () if tag == "supermega"]
        current_extra = list(current.get("extraChargedMoves") or ())
        current_tags = list(current.get("tags") or ())
        extra_added = [mid for mid in live_extra if mid not in current_extra]
        tags_added = [tag for tag in live_tags if tag not in current_tags]
        if extra_added or tags_added:
            mega_plus[species_id] = {
                "tags": tags_added,
                "extraChargedMoves": extra_added,
            }

    overlay = {
        "schema_version": 1,
        "source": UPSTREAM,
        "upstream_timestamp": live.get("timestamp"),
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "sha256": sha256(live_bytes).hexdigest(),
        "species_added": species_added,
        "species_released": sorted(species_released),
        "moves_added": moves_added,
        "learnset_additions": learnset_additions,
        "mega_plus": mega_plus,
        "held_species": held_species,
        "held_moves": held_moves,
    }
    return validate_overlay(overlay)


def fetch_live_gamemaster():
    data, raw = fetch_json()
    validate(data)
    return data, raw


def overlay_changed(previous, overlay):
    if not previous:
        return bool(
            overlay["species_added"] or overlay["species_released"] or overlay["moves_added"]
            or overlay["learnset_additions"] or overlay["mega_plus"]
        )
    keys = ("species_added", "species_released", "moves_added", "learnset_additions", "mega_plus")
    return any(previous.get(key) != overlay.get(key) for key in keys)


def public_overlay_summary(overlay):
    if not overlay:
        return {
            "species_added": [],
            "species_released": [],
            "moves_added": [],
            "mega_plus": [],
            "held_species": [],
            "held_moves": [],
        }
    return {
        "species_added": [row["speciesId"] for row in overlay.get("species_added") or ()],
        "species_released": list(overlay.get("species_released") or ()),
        "moves_added": [row["moveId"] for row in overlay.get("moves_added") or ()],
        "mega_plus": sorted((overlay.get("mega_plus") or {}).keys()),
        "held_species": list(overlay.get("held_species") or ()),
        "held_moves": list(overlay.get("held_moves") or ()),
        "upstream_timestamp": overlay.get("upstream_timestamp"),
        "fetched_at": overlay.get("fetched_at"),
        "sha256": overlay.get("sha256"),
    }

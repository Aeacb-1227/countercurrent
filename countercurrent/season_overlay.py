"""Reviewed battle-data overlays anchored to an exact historical source."""
from hashlib import sha256
import json
from pathlib import Path

DAYDREAM_DESTINATIONS = "daydream-destinations"
SEASONS = (DAYDREAM_DESTINATIONS,)
_DAYDREAM_PATH = Path(__file__).resolve().parents[1] / "data/pvpoke/daydream-destinations-2026-12-01.json"


def apply_season_overlay(raw, source_bytes, season):
    """Amend a freshly loaded upstream feed before deriving historical forms."""
    if season != DAYDREAM_DESTINATIONS:
        raise ValueError("Unknown season overlay: " + str(season))
    overlay_bytes = _DAYDREAM_PATH.read_bytes()
    overlay = json.loads(overlay_bytes)
    if overlay["schema_version"] != 1 or overlay["season_id"] != season:
        raise ValueError("Unexpected season overlay identity")
    base_sha256 = sha256(source_bytes).hexdigest()
    if base_sha256 != overlay["base_gamemaster_sha256"]:
        raise ValueError("Season overlay requires its reviewed Game Master base")

    moves = {move["moveId"]: move for move in raw["moves"]}
    forms = {form["speciesId"]: form for form in raw["pokemon"]}
    for move_id, changes in overlay["move_changes"].items():
        for field, (before, after) in changes.items():
            if moves[move_id].get(field) != before:
                raise ValueError(f"Season overlay base value mismatch for {move_id}.{field}")
            moves[move_id][field] = after

    for move in overlay.get("move_additions", ()):
        move_id = move["moveId"]
        if move_id in moves:
            raise ValueError(f"Season overlay move already exists: {move_id}")
        moves[move_id] = move
        raw["moves"].append(move)

    for species_id, changes in overlay.get("form_changes", {}).items():
        if species_id not in forms:
            raise ValueError(f"Missing season overlay species: {species_id}")
        form = forms[species_id]
        for field, (before, after) in changes.items():
            if form.get(field) != before:
                raise ValueError(f"Season overlay base value mismatch for {species_id}.{field}")
            form[field] = after

    additions = overlay["learnset_additions"]
    for species_id in additions:
        if species_id not in forms:
            raise ValueError("Missing season overlay species: " + species_id)
    for species_id, form in forms.items():
        # A normal TM on a base form carries over to its Shadow and Mega
        # entries. A regional forme keeps its separate base identity.
        base_id = species_id.removesuffix("_shadow")
        if "mega" in form.get("tags", ()):
            base_id = base_id.split("_mega", 1)[0]
        for slot, moves_added in additions.get(base_id, {}).items():
            for move_id in moves_added:
                if move_id not in moves or slot not in ("fastMoves", "chargedMoves"):
                    raise ValueError(f"Invalid season move assignment for {species_id}: {move_id}")
                if move_id not in form[slot]:
                    form[slot].append(move_id)

    raw["season_overlay"] = {
        "season_id": season,
        "effective_at": overlay["effective_at"],
        "base_gamemaster_sha256": base_sha256,
        "overlay_sha256": sha256(overlay_bytes).hexdigest(),
        "sources": overlay["sources"],
    }
    return raw

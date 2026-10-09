"""Independent integrity audits for the versioned PvPoke mechanics feed.

The audit guards against malformed/corrupt updates; it does NOT certify the
upstream source against Niantic's live server, released availability, or cup rules.
"""
from __future__ import annotations
from collections import Counter
from math import isfinite
from re import fullmatch


def audit_source(data: dict) -> dict:
    """Raise ValueError for a mechanically incoherent snapshot.

    New moves, species, forms, and *valid new move IDs* are accepted without
    any hard-coded allowlist. This is deliberate for long-term updates.
    """
    if not isinstance(data, dict):
        raise ValueError("Source root must be an object")
    species = data.get("pokemon")
    moves = data.get("moves")
    if not isinstance(species, list) or len(species) < 1000:
        raise ValueError("Unreasonably small or invalid species list")
    if not isinstance(moves, list) or len(moves) < 250:
        raise ValueError("Unreasonably small or invalid move list")
    ids, move_ids = set(), set()
    for move in moves:
        if not isinstance(move, dict) or not isinstance(move.get("moveId"), str) or not move["moveId"]:
            raise ValueError("Invalid move record or identifier")
        mid = move["moveId"]
        if fullmatch(r"[A-Za-z0-9_]+",mid) is None:
            raise ValueError(f"Unsafe or malformed move identifier: {mid!r}")
        if mid in move_ids:
            raise ValueError(f"Duplicate move {mid}")
        move_ids.add(mid)
        if not isinstance(move.get("type"), str) or not move["type"]:
            raise ValueError(f"Invalid type of move {mid}")
        for field in ("power", "energy", "energyGain"):
            x = move.get(field)
            if type(x) not in (int, float) or not isfinite(x) or x < 0:
                raise ValueError(f"Invalid {field} for move {mid}")
        if type(move.get("turns")) is not int or move["turns"] < 1:
            raise ValueError(f"Invalid turns for move {mid}")
    n_released = 0
    bad_reference = []
    n_special = 0
    for p in species:
        if not isinstance(p, dict) or not isinstance(p.get("speciesId"), str) or not p["speciesId"]:
            raise ValueError("Invalid species record or identifier")
        pid = p["speciesId"]
        if fullmatch(r"[A-Za-z0-9_]+",pid) is None:
            raise ValueError(f"Unsafe or malformed species identifier: {pid!r}")
        if pid in ids:
            raise ValueError(f"Duplicate species {pid}")
        ids.add(pid)
        stats = p.get("baseStats")
        if not isinstance(stats, dict):
            raise ValueError(f"Missing base stats for {pid}")
        for field in ("atk", "def", "hp"):
            x = stats.get(field)
            if type(x) not in (int,float) or not isfinite(x) or x <= 0:
                raise ValueError(f"Invalid base stat {field} for {pid}")
        types = p.get("types")
        if not isinstance(types, list) or not 1 <= len(types) <= 2 or any(not isinstance(t,str) or not t for t in types):
            raise ValueError(f"Invalid types for {pid}")
        if type(p.get("released")) is not bool:
            raise ValueError(f"Release flag missing for {pid}")
        n_released += int(p["released"])
        normal_pool = []
        for key in ("fastMoves", "chargedMoves"):
            values = p.get(key)
            if not isinstance(values,list):
                raise ValueError(f"Missing {key} for {pid}")
            normal_pool += values
        extra = p.get("extraChargedMoves", [])
        if not isinstance(extra,list):
            raise ValueError(f"Invalid special-move list for {pid}")
        for key in ("eliteMoves", "legacyMoves"):
            vals = p.get(key, [])
            if not isinstance(vals,list):
                raise ValueError(f"Invalid {key} for {pid}")
            if not set(vals).issubset(set(normal_pool)):
                raise ValueError(f"{pid}: {key} contains a nonselectable move")
        for mid in normal_pool + extra:
            if not isinstance(mid,str) or mid not in move_ids:
                raise ValueError(f"{pid}: unknown move {mid!r}")
        if extra or p.get("formChange"):
            n_special += 1
        ref = p.get("defaultIVs",{}).get("cp1500")
        if ref is None or not isinstance(ref,list) or len(ref) != 4:
            raise ValueError(f"Missing cp1500 reference IVs for {pid}")
        level, *ivs = ref
        if type(level) not in (int,float) or not 1 <= level <= 55 or (level*2)%1:
            raise ValueError(f"Invalid cp1500 reference level for {pid}")
        if any(type(iv) is not int or not 0 <= iv <= 15 for iv in ivs):
            raise ValueError(f"Invalid cp1500 reference IVs for {pid}")
        if level < p.get("levelFloor",1):
            bad_reference.append(pid)
    return {
        "species_count":len(species), "move_count":len(moves),
        "released_flag_true":n_released,
        "released_flag_false":len(species)-n_released,
        "special_mechanic_entries":n_special,
        "reference_level_below_floor":sorted(bad_reference),
        "warning":("The source's released flag is not independently verified. "
                   "Reference levels below floor are statistical references only, "
                   "not obtainable Pokémon."),
    }

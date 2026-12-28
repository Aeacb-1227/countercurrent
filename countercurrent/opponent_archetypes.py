"""Tag opposing Pokémon from source stats and the standard meta moveset.

Move-based tags use the format's standard meta kit, or an explicitly noted
off-meta move. They never scan the full theoretical movepool. Tags are not
viability ranks and do not invent unseen opponent moves.
"""
from __future__ import annotations

import re

from .box import reference_kits
from .catalog import battle_stats, load_reference_cpm, representative_stats
from .rulesets import is_mega_form


ARCHETYPE_LABELS = {
    "bulky": "Bulky",
    "glass_cannon": "Glass cannon",
    "fast_move_pressure": "Fast-move pressure",
    "charged_move_pressure": "Charged-move pressure",
    "spammy": "Spammy / shield pressure",
    "nuke": "Nuke / closer",
}

CAP_KEYS = {"little": "cp500", "great": "cp1500", "ultra": "cp2500"}
LEAGUE_FOR_FORMAT = {
    "great": "great", "great-mega": "great",
    "ultra": "ultra", "ultra-mega": "ultra",
    "master": "master", "master-mega": "master",
    "little": "little",
}


def _percentile(values, fraction):
    ordered = sorted(values)
    if not ordered:
        return None
    index = min(len(ordered) - 1, max(0, int(round((len(ordered) - 1) * fraction))))
    return ordered[index]


def _move_rates(catalog, move_id, *, fast):
    move = catalog.moves.get(move_id) or {}
    turns = move.get("turns") or 0
    if turns <= 0:
        return None
    if fast:
        return {
            "dpt": (move.get("power") or 0) / turns,
            "ept": (move.get("energyGain") or 0) / turns,
        }
    energy = move.get("energy") or 0
    power = move.get("power") or 0
    return {
        "energy": energy,
        "power": power,
        "dpe": (power / energy) if energy else None,
    }


def _kit_for(catalog, species_id, league, observed=None):
    if observed and observed.get("fast_move") and observed.get("charged_moves"):
        return {
            "species_id": species_id,
            "fast_move": observed["fast_move"],
            "charged_moves": list(observed["charged_moves"]),
        }, "observed_off_meta_or_noted_moves"
    kits = reference_kits(league)
    kit = kits.get(species_id)
    if kit and kit.get("fast_move") and kit.get("charged_moves"):
        return kit, "standard_meta_moveset"
    return None, "meta_kit_unavailable"


def _stats_for(catalog, species_id, league, cpms):
    species = catalog.species[species_id]
    cap_key = CAP_KEYS.get(league)
    try:
        if cap_key:
            return representative_stats(species, cpms, cap_key)
        ref = species.get("defaultIVs", {}).get("cp2500")
        ivs = tuple(ref[1:]) if isinstance(ref, list) and len(ref) == 4 else (15, 15, 15)
        return battle_stats(species, ivs, 50, cpms)
    except (ValueError, KeyError, TypeError):
        return None


_THRESHOLD_CACHE = {}


def league_thresholds(catalog, league):
    key = (id(catalog), league, len(catalog.species), len(catalog.moves))
    if key in _THRESHOLD_CACHE:
        return _THRESHOLD_CACHE[key]
    cpms = load_reference_cpm()
    bulk, attack, dpt, ept, cheap, dpe = [], [], [], [], [], []
    for sid, species in catalog.species.items():
        if is_mega_form(species) and league in {"little"}:
            continue
        stats = _stats_for(catalog, sid, league, cpms)
        kit, _ = _kit_for(catalog, sid, league)
        if stats is None or kit is None:
            continue
        bulk.append(stats.defense * stats.hp)
        attack.append(stats.attack)
        fast = _move_rates(catalog, kit["fast_move"], fast=True)
        if fast:
            dpt.append(fast["dpt"])
            ept.append(fast["ept"])
        charged = [_move_rates(catalog, mid, fast=False) for mid in kit["charged_moves"]]
        charged = [row for row in charged if row]
        if charged:
            cheap.append(min(row["energy"] for row in charged))
            dpe.append(max((row["dpe"] or 0) for row in charged))
    thresholds = {
        "bulk_high": _percentile(bulk, 0.66),
        "bulk_low": _percentile(bulk, 0.33),
        "attack_high": _percentile(attack, 0.66),
        "dpt_high": _percentile(dpt, 0.66),
        "ept_high": _percentile(ept, 0.66),
        "cheap_low": _percentile(cheap, 0.33),
        "dpe_high": _percentile(dpe, 0.66),
        "pool_size": len(bulk),
    }
    _THRESHOLD_CACHE[key] = thresholds
    return thresholds


def _mentioned(blob, token):
    if not token:
        return False
    return re.search(r"(?<!\w)" + re.escape(token) + r"(?!\w)", blob) is not None


def noted_moves_for_species(catalog, species_id, text, *, league="great"):
    """Return explicitly named legal moves for this species, or None."""
    if not text or species_id not in catalog.species:
        return None
    blob = " ".join(str(text).casefold().replace("_", " ").split())
    species = catalog.species[species_id]
    found_fast = []
    found_charged = []
    for move_id in species.get("fastMoves") or ():
        name = (catalog.moves.get(move_id) or {}).get("name") or move_id
        token = name.casefold()
        if _mentioned(blob, token) or _mentioned(blob, move_id.casefold().replace("_", " ")):
            found_fast.append(move_id)
    for move_id in species.get("chargedMoves") or ():
        name = (catalog.moves.get(move_id) or {}).get("name") or move_id
        token = name.casefold()
        if _mentioned(blob, token) or _mentioned(blob, move_id.casefold().replace("_", " ")):
            found_charged.append(move_id)
    if not found_fast and not found_charged:
        return None
    league_kit, _ = _kit_for(catalog, species_id, league)
    fast = found_fast[0] if found_fast else (league_kit or {}).get("fast_move")
    charged = found_charged[:2] or list((league_kit or {}).get("charged_moves") or [])
    if not fast or not charged:
        return None
    return {"fast_move": fast, "charged_moves": charged}


def tag_species(catalog, species_id, *, fmt="great", thresholds=None, observed=None):
    league = LEAGUE_FOR_FORMAT.get(fmt, "great")
    if species_id not in catalog.species:
        return {
            "species_id": species_id,
            "resolved": False,
            "tags": [],
            "tag_labels": [],
            "equipment_basis": None,
            "metrics": None,
        }
    thresholds = thresholds or league_thresholds(catalog, league)
    stats = _stats_for(catalog, species_id, league, load_reference_cpm())
    kit, basis = _kit_for(catalog, species_id, league, observed=observed)
    tags = []
    metrics = {}
    if stats is not None:
        bulk = stats.defense * stats.hp
        metrics.update({
            "attack": stats.attack,
            "defense": stats.defense,
            "hp": stats.hp,
            "bulk": bulk,
            "stat_product": stats.stat_product,
            "cp": stats.cp,
            "level": stats.level,
        })
        if thresholds["bulk_high"] is not None and bulk >= thresholds["bulk_high"]:
            tags.append("bulky")
        if (thresholds["attack_high"] is not None and thresholds["bulk_low"] is not None
                and stats.attack >= thresholds["attack_high"] and bulk <= thresholds["bulk_low"]):
            tags.append("glass_cannon")
    if kit:
        fast = _move_rates(catalog, kit["fast_move"], fast=True)
        charged = [_move_rates(catalog, mid, fast=False) for mid in kit["charged_moves"]]
        charged = [row for row in charged if row]
        if fast:
            metrics["fast_dpt"] = fast["dpt"]
            metrics["fast_ept"] = fast["ept"]
            if thresholds["dpt_high"] is not None and fast["dpt"] >= thresholds["dpt_high"]:
                tags.append("fast_move_pressure")
            if thresholds["ept_high"] is not None and fast["ept"] >= thresholds["ept_high"]:
                tags.append("charged_move_pressure")
        if charged:
            cheapest = min(row["energy"] for row in charged)
            best_dpe = max((row["dpe"] or 0) for row in charged)
            metrics["cheapest_charge_energy"] = cheapest
            metrics["best_charge_dpe"] = best_dpe
            if thresholds["cheap_low"] is not None and cheapest <= thresholds["cheap_low"]:
                tags.append("spammy")
            nuke_moves = [row for row in charged
                          if row["dpe"] is not None and thresholds["dpe_high"] is not None
                          and row["dpe"] >= thresholds["dpe_high"] and row["energy"] >= 50]
            if nuke_moves:
                tags.append("nuke")
        metrics["fast_move"] = kit["fast_move"]
        metrics["charged_moves"] = list(kit["charged_moves"])
    # Preserve a stable tag order matching ARCHETYPE_LABELS.
    ordered = [name for name in ARCHETYPE_LABELS if name in tags]
    return {
        "species_id": species_id,
        "resolved": True,
        "tags": ordered,
        "tag_labels": [ARCHETYPE_LABELS[name] for name in ordered],
        "equipment_basis": basis,
        "metrics": metrics,
        "thresholds": {key: thresholds[key] for key in thresholds if key != "pool_size"},
        "threshold_pool_size": thresholds["pool_size"],
        "moves_observed": basis == "observed_off_meta_or_noted_moves",
        "meta_kit_used": basis == "standard_meta_moveset",
    }


def tag_team(catalog, members, *, fmt="great", thresholds=None, observed=None):
    league = LEAGUE_FOR_FORMAT.get(fmt, "great")
    thresholds = thresholds or league_thresholds(catalog, league)
    observed = observed or {}
    tagged = [tag_species(catalog, sid, fmt=fmt, thresholds=thresholds,
                          observed=observed.get(sid)) if sid else None
              for sid in members]
    counts = {name: 0 for name in ARCHETYPE_LABELS}
    for row in tagged:
        if not row:
            continue
        for tag in row["tags"]:
            counts[tag] += 1
    team_tags = [name for name, count in counts.items() if count]
    return {
        "members": tagged,
        "team_tags": team_tags,
        "team_tag_labels": [ARCHETYPE_LABELS[name] for name in team_tags],
        "tag_counts": counts,
    }

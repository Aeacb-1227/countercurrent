"""Read-only changes between two validated snapshots, in OLD to NEW order."""
from __future__ import annotations

from . import sync_cups, sync_pvpoke
from .sync_sources import _LEARNSETS, require


def _fields(old, new):
    """Keep the native names, including individual stat and buff fields."""
    changes = {}
    for key in sorted(old.keys() | new.keys()):
        a, b = old.get(key), new.get(key)
        if a == b:
            continue
        if isinstance(a, dict) and isinstance(b, dict):
            changes[key] = _fields(a, b)
        else:
            changes[key] = {"before": a, "after": b}
    return changes


def _rows(old, new):
    return {
        "added": {k: new[k] for k in sorted(new.keys() - old.keys())},
        "removed": {k: old[k] for k in sorted(old.keys() - new.keys())},
        "changed": {k: _fields(old[k], new[k]) for k in sorted(old.keys() & new.keys())
                    if old[k] != new[k]},
    }


def _master(source, data):
    if source == "pvpoke":
        return sync_pvpoke.project(data)
    # Learnsets are pools, unlike the ordered team and tournament move slots.
    species = {}
    for key, row in data["pokemon"].items():
        species[key] = dict(row)
        for field in _LEARNSETS:
            if field in row:
                species[key][field] = sorted(row[field], key=lambda move: (type(move).__name__, move))
    return {"species": species, "moves": data["combat_moves"],
            "cups": data.get("cups")}


def _cups(old, new, cap):
    before, after = old.get("cups"), new.get("cups")
    if before is None or after is None:
        return {"status": "unavailable", "before_available": before is not None,
                "after_available": after is not None}

    def matches(cup, species):
        if cap is None:
            return sync_cups.eligible_ids(cup, species)
        return sync_pvpoke.eligible_ids(cup, species, cap)

    # Evaluate both rosters even when rules are identical. A type change,
    # new evolution or move acquisition alone can affect a cup.
    changes = {}
    for name in sorted(before.keys() & after.keys()):
        a = matches(before[name], old["species"])
        b = matches(after[name], new["species"])
        rules = _fields(before[name], after[name])
        if rules or a != b:
            changes[name] = {"rules": rules, "gained": sorted(b - a), "lost": sorted(a - b)}
    return {"status": "source_filters_only", "added": sorted(after.keys() - before.keys()),
            "removed": sorted(before.keys() - after.keys()), "changed": changes}


def _meta(data):
    if "teams" in data:
        return "teams", {"/".join(row["species_ids"]): {"count": row["count"]}
                         for row in data["teams"]}
    section, key = ("usage", "pokemon") if "usage" in data else ("movesets", "speciesId")
    return section, {r[key]: {k: v for k, v in r.items() if k != key} for r in data[section]}


def compare(before, after, cap=None):
    source, scope, old = before
    require(source == after[0] and scope == after[1], "incompatible snapshot sources or scopes")
    new = after[2]
    if source == "pvpoke":
        cap = 1500 if cap is None else cap
        require(cap >= 10, "cup CP cap must be at least 10")
        scope = {"cp_cap": cap}
    else:
        require(cap is None, "--cap applies only to PvPoke Game Masters")

    report = {"ok": True, "source": source, "scope": scope}
    if source in ("pokeminers", "pvpoke"):
        a, b = _master(source, old), _master(source, new)
        for key in ("moves", "species"):
            report[key] = _rows(a[key], b[key])
        cups = report["cup_eligibility"] = _cups(a, b, cap)
        report["changed"] = (a["moves"] != b["moves"] or a["species"] != b["species"]
                             or any(cups.get(k) for k in ("added", "removed", "changed")))
    else:
        section, left = _meta(old)
        _, right = _meta(new)
        report[section] = _rows(left, right)
        if source == "gobattlelog":
            report["history"] = _fields({k: v for k, v in old.items() if k != section},
                                        {k: v for k, v in new.items() if k != section})
        report["changed"] = old != new
        report["cup_eligibility"] = {"status": "unavailable"}
    return report

"""Battle fields and source cup filters from a local PvPoke Game Master."""
import re

from .source_cup_filters import _filters, _matches
from .sync_sources import _id, _positive, _species, require


def _token(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_-]+", value)


def _tokens(values, check=_token):
    require(isinstance(values, list) and all(map(check, values)), "invalid PvPoke list")
    return sorted(set(values))


def _fields(row, keys, valid):
    fields = {key: row[key] for key in keys if key in row}
    require(all(map(valid, fields.values())), "invalid PvPoke field")
    return fields


def _buffs(pair):
    return (isinstance(pair, list) and len(pair) == 2
            and all(type(n) is int and -4 <= n <= 4 for n in pair))


def _move(row):
    require("power" in row, "missing PvPoke power")
    out = _fields(row, ("power", "energy", "energyGain", "cooldown", "turns"),
                  lambda n: type(n) is int and n >= 0)
    out.update(_fields(row, ("type", "category", "damageMethod", "buffTarget"), _token))
    out.update(_fields(row, ("buffs", "buffsSelf", "buffsOpponent"), _buffs))
    out.update(_fields(row, ("isMegaMove",), lambda x: type(x) is bool))
    if "buffApplyChance" in row:
        chance = row["buffApplyChance"]
        # PvPoke also publishes fractional probabilities as strings such as ".125".
        if isinstance(chance, str) and re.fullmatch(r"[01]|[01]?\.[0-9]+", chance):
            chance = float(chance)
        require(type(chance) in (int, float) and 0 <= chance <= 1, "invalid PvPoke probability")
        out["buffApplyChance"] = chance
    if "tags" in row:
        out["tags"] = _tokens(row["tags"])
    return out


_LEARNSETS = ("fastMoves", "chargedMoves", "extraChargedMoves", "eliteMoves", "legacyMoves")


def _pokemon(row):
    stats = row.get("baseStats")
    require(isinstance(stats, dict) and set(stats) == {"atk", "def", "hp"} and
            all(map(_positive, stats.values())), "invalid PvPoke base stats")
    out = {"baseStats": stats}
    for key in ("types", "tags", *_LEARNSETS):
        if key in row:
            out[key] = _tokens(row[key], _id if key.endswith("Moves") else _token)
    out.update(_fields(row, ("released",), lambda x: type(x) is bool))
    out.update(_fields(row, ("levelFloor",), _positive))
    out.update(_fields(row, ("nativeStatBuffs",), _buffs))
    family = row.get("family", {})
    require(isinstance(family, dict), "invalid PvPoke family")
    if "evolutions" in family:
        out["family"] = {"evolutions": _tokens(family["evolutions"], _species)}
    return out


def _cup(row):
    out = _fields(row, ("league", "levelCap", "partySize"), _positive)
    for side in ("include", "exclude"):
        try:
            rules = _filters(row, side)
        except (TypeError, ValueError):
            raise ValueError("invalid PvPoke cup filter") from None
        grouped = {}
        for kind, values, leagues, _ in rules:
            if values:
                grouped.setdefault((kind, tuple(sorted(set(leagues)))), set()).update(values)
        out[side] = [dict(filterType=kind, values=sorted(values), leagues=list(leagues))
                     for (kind, leagues), values in sorted(grouped.items())]
    return out


def project(doc: dict) -> dict:
    require(isinstance(doc, dict), "expected a PvPoke Game Master")
    result = {}
    for section, key, valid, project_row, label in (
        ("moves", "moveId", _id, _move, "moves"),
        ("pokemon", "speciesId", _species, _pokemon, "species"),
        ("cups", "name", _token, _cup, "cups"),
    ):
        if section == "cups" and section not in doc:
            continue
        rows = doc.get(section)
        require(isinstance(rows, list) and (section == "cups" or rows), "invalid PvPoke collection")
        result[label] = {}
        for row in rows:
            require(isinstance(row, dict) and valid(row.get(key)) and row[key] not in result[label],
                    "missing, invalid or duplicate PvPoke identifier")
            result[label][row[key]] = project_row(row)
    for mon in result["species"].values():
        require(all(move in result["moves"] for key in _LEARNSETS for move in mon.get(key, ())),
                "unknown PvPoke learnset move")
    return result


def eligible_ids(cup, species, cap):
    """Apply source filters only, without assuming live eligibility or CP feasibility."""
    require(type(cap) is int and cap >= 10, "invalid cup CP cap")

    def active(side):
        return [(kind, values) for kind, values, leagues, _ in _filters(cup, side)
                if values and (not leagues or cap in leagues)]

    include, exclude = active("include"), active("exclude")
    matches = set()
    for sid, row in species.items():
        mon = dict(row, speciesId=sid)
        if (not include or any(_matches(mon, *r) for r in include)) and not any(
                _matches(mon, *r) for r in exclude):
            matches.add(sid)
    return matches

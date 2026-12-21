"""Validate public source formats and retain only the battle data used for review."""
from __future__ import annotations

from collections import Counter
from datetime import UTC, date, datetime
import json
import math
import re

from .sync_cups import normalize_cup
from .sync_shiori import parties


class InvalidSource(ValueError):
    """A validation failure with a safe, source-independent diagnostic."""


def require(valid, message):
    if not valid:
        raise InvalidSource(message)


def _unique_object(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate JSON key")
    return result


def _finite(token):
    number = float(token)
    require(math.isfinite(number), "non-finite number")
    return number


def read_json(raw: bytes):
    return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique_object,
                      parse_constant=_finite, parse_float=_finite)


def _id(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Z0-9_]+", value)


def _type_id(value):
    return isinstance(value, str) and re.fullmatch(r"POKEMON_TYPE_[A-Z]+", value)


def _move_id(value):
    # New moves sometimes precede their enum names in the dump.
    return _id(value) or (type(value) is int and value > 0)


def _positive(value):
    return type(value) is int and value > 0


def _rate(value):
    return type(value) in (int, float) and 0 <= value <= 1


_LEARNSETS = ("quickMoves", "cinematicMoves", "eliteQuickMove", "eliteCinematicMove",
              "nonTmQuickMoves", "nonTmCinematicMoves")
_POKEMON = {"pokemonId", "form", "type", "type2", "stats", *_LEARNSETS}
_MOVES = {"uniqueId", "type", "power", "energyDelta", "durationTurns", "buffs"}
_STAGES = {side + stat + "StatStageChange" for side in ("attacker", "target")
           for stat in ("Attack", "Defense")}


def game_master(templates):
    require(isinstance(templates, list), "expected Game Master template list")
    seen = set()
    pokemon, moves, cups = {}, {}, {}
    for item in templates:
        require(isinstance(item, dict) and isinstance(item.get("data"), dict),
                "invalid Game Master envelope")
        key, record = item.get("templateId"), item["data"]
        require(isinstance(key, str) and key.strip() and key == record.get("templateId")
                and key not in seen, "missing, duplicate or mismatched template ID")
        seen.add(key)
        if "combatLeague" in record:
            cups[key] = normalize_cup(record["combatLeague"])
        for field, target, allowed in (("pokemonSettings", pokemon, _POKEMON),
                                       ("combatMove", moves, _MOVES)):
            if field in record:
                row = record[field]
                require(isinstance(row, dict), "invalid battle template")
                target[key] = {k: v for k, v in row.items() if k in allowed}
    data = {"pokemon": pokemon, "combat_moves": moves}
    if cups:
        data["cups"] = cups
    return data


def _validate_master(data):
    # Earlier v1 files have no combatLeague projection. Absence means unknown.
    require(set(data) - {"cups"} == {"pokemon", "combat_moves"} and
            all(isinstance(rows, dict) and rows for rows in data.values()),
            "missing Pokémon or PvP moves")
    for key, cup in data.get("cups", {}).items():
        require(_id(key) and key not in data["pokemon"] and key not in data["combat_moves"]
                and normalize_cup(cup) == cup, "invalid combat league")
    energy_by_id = {}
    for key, move in data["combat_moves"].items():
        require(_id(key) and isinstance(move, dict) and move.keys() <= _MOVES
                and _type_id(move.get("type")) and _move_id(move.get("uniqueId"))
                and move["uniqueId"] not in energy_by_id, "invalid or duplicate combat move")
        power, energy, duration = (move.get(k, 0) for k in ("power", "energyDelta", "durationTurns"))
        require(type(power) in (float, int) and power >= 0 and type(energy) is int
                and -100 <= energy <= 100 and type(duration) is int and duration >= 0,
                "invalid combat move numbers")
        energy_by_id[move["uniqueId"]] = energy
        buffs = move.get("buffs", {})
        require(isinstance(buffs, dict) and (not buffs or _rate(buffs.get("buffActivationChance"))),
                "invalid buff probability")
        for field, change in buffs.items():
            if field != "buffActivationChance":
                require(field in _STAGES and type(change) is int and -4 <= change <= 4,
                        "invalid stat change")

    identities = set()
    for key, mon in data["pokemon"].items():
        require(_id(key) and key not in data["combat_moves"] and isinstance(mon, dict)
                and mon.keys() <= _POKEMON and _id(mon.get("pokemonId")) and _type_id(mon.get("type"))
                and ("form" not in mon or _id(mon["form"]))
                and ("type2" not in mon or _type_id(mon["type2"])), "invalid Pokémon identity")
        identity = (mon["pokemonId"], mon.get("form"))
        require(identity not in identities, "duplicate Pokémon identity")
        identities.add(identity)
        stats = mon.get("stats")
        require(isinstance(stats, dict) and set(stats) == {"baseAttack", "baseDefense", "baseStamina"}
                and all(map(_positive, stats.values())), "invalid base stats")
        # Smeargle learns through snapshots and lacks the ordinary move lists.
        for field in _LEARNSETS:
            if field in mon or (field in _LEARNSETS[:2] and mon["pokemonId"] != "SMEARGLE"):
                ids = mon.get(field)
                require(isinstance(ids, list) and ids and
                        all(_move_id(i) and i in energy_by_id for i in ids)
                        and len(ids) == len(set(ids)),
                        "missing, unknown or duplicate learnset move")
                fast = field in ("quickMoves", "eliteQuickMove", "nonTmQuickMoves")
                require(all((energy_by_id[i] >= 0) == fast for i in ids),
                        "wrong energy direction for learnset slot")


def _species(value):
    return isinstance(value, str) and re.fullmatch(r"[a-z][a-z0-9_]*", value)


def _team(ids):
    require(isinstance(ids, list) and len(ids) == 3 and all(map(_species, ids))
        and len(set(ids)) == 3, "invalid team")
    return tuple(ids)


def _teams(entries):
    return [{"species_ids": list(ids), "count": n} for ids, n in sorted(entries)]


def battle_log(feed, league):
    require(isinstance(feed, dict) and feed.get("league") == league
            and isinstance(feed.get("records"), list), "invalid history or wrong league")
    counts = Counter()
    seen = set()
    dates = []
    incomplete = 0
    for row in feed["records"]:
        require(isinstance(row, dict) and isinstance(row.get("oppo_team"), str)
                and isinstance(row.get("set_key"), str) and row["set_key"]
                and type(row.get("idx")) is int and row["idx"] >= 0
                and type(row.get("time")) in (int, float) and 0 < row["time"] < 253402300799,
                "invalid history record")
        identity = (row["set_key"], row["idx"])
        require(identity not in seen, "duplicate battle")
        seen.add(identity)
        ids = [slot.partition(":")[0] for slot in row["oppo_team"].split("/")]
        if "?" in ids:
            require(len(ids) == 3 and all(re.fullmatch(r"\?|[a-z][a-z0-9_]*", i) for i in ids),
                    "malformed incomplete team")
            incomplete += 1
            continue
        counts[_team(ids)] += 1
        dates.append(datetime.fromtimestamp(row["time"], UTC).date())
    require(counts, "no complete opponent teams")
    return {"teams": _teams(counts.items()), "incomplete": incomplete,
            "window_start": min(dates).isoformat(), "window_end": max(dates).isoformat()}


_SET_FIELDS = {"speciesId", "fastMove", "chargedMoves", "shadowType", "level", "ivs"}
_USAGE_FIELDS = {"pokemon", "count", "usageRate"}


def tournament(feed, event):
    require(isinstance(feed, list) and feed, "missing tournament feed")
    fields, label, key = ((_USAGE_FIELDS, "usage", "pokemon") if event else
                          (_SET_FIELDS, "movesets", "speciesId"))
    entries = []
    for row in feed:
        require(isinstance(row, dict) and isinstance(row.get(key), str),
                "invalid tournament entry")
        entries.append({k: v for k, v in row.items() if k in fields})
    return {label: sorted(entries, key=lambda r: r[key])}


def _validate_tournament(data, event):
    label = "usage" if event else "movesets"
    require(set(data) == {label} and isinstance(data[label], list) and data[label],
            "invalid tournament snapshot")
    previous = ""
    for row in data[label]:
        require(isinstance(row, dict), "invalid tournament row")
        if event:
            # Dracoviz publishes names, not necessarily PvPoke species IDs.
            name = row.get("pokemon")
            require(set(row) == _USAGE_FIELDS and isinstance(name, str)
                    and name.isprintable() and name.strip() == name
                    and _positive(row["count"]) and _rate(row["usageRate"]),
                    "invalid tournament usage")
        else:
            name, charged = row.get("speciesId"), row.get("chargedMoves")
            require(row.keys() <= _SET_FIELDS and _species(name) and _id(row.get("fastMove"))
                    and isinstance(charged, list) and len(charged) == 2 and all(map(_id, charged))
                    and len({row["fastMove"], *charged}) == 3
                    and ("shadowType" not in row or row["shadowType"] == "shadow"),
                    "invalid tournament moveset")
            if "level" in row:
                level = row["level"]
                require(type(level) in (int, float) and 1 <= level <= 51 and level % 0.5 == 0,
                        "invalid level")
            if "ivs" in row:
                ivs = row["ivs"]
                require(isinstance(ivs, list) and len(ivs) == 3
                        and all(type(iv) is int and 0 <= iv <= 15 for iv in ivs), "invalid IVs")
        require(name > previous, "empty, duplicate or unsorted tournament entry")
        previous = name


def normalize(source, raw, scope):
    if source == "pokeshiori":
        entries = parties(raw.decode("utf-8-sig"), season=scope["season"],
                          league=scope["league"].replace("-", "_"))
        return {"teams": _teams(entries)}
    feed = read_json(raw)
    if source == "pokeminers":
        return game_master(feed)
    if source == "gobattlelog":
        return battle_log(feed, scope["league"])
    return tournament(feed, "event" in scope)


def validate(source, data, scope):
    """Apply the same schema to normalized downloads and cached snapshots."""
    require(isinstance(data, dict), "invalid snapshot data")
    if source == "pokeminers":
        _validate_master(data)
        if scope.get("origin") != "import":
            require(len(data["pokemon"]) >= 1000 and len(data["combat_moves"]) >= 250,
                    "unexpectedly small public Game Master")
        return
    if source == "tournament":
        return _validate_tournament(data, "event" in scope)
    expected = {"teams"}
    if source == "gobattlelog":
        expected.update(("incomplete", "window_start", "window_end"))
        require(type(data.get("incomplete")) is int and data["incomplete"] >= 0
                and all(isinstance(data.get(k), str) for k in ("window_start", "window_end"))
                and date.fromisoformat(data["window_start"]) <= date.fromisoformat(data["window_end"]),
                "invalid history window")
    require(set(data) == expected and isinstance(data["teams"], list) and data["teams"],
            "empty or malformed party table")
    previous = ()
    for row in data["teams"]:
        require(isinstance(row, dict) and set(row) == {"species_ids", "count"}
                and _positive(row["count"]), "invalid team count")
        ids = _team(row["species_ids"])
        require(ids > previous, "duplicate or unsorted team")
        previous = ids

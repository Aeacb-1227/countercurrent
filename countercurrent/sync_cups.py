"""Project explicit Game Master combatLeague rules for offline comparison."""
import re


_CONDITIONS = {
    "POKEMON_WHITELIST": "pokemonWhiteList",
    "POKEMON_BANLIST": "pokemonBanList",
    "WITH_POKEMON_TYPE": "withPokemonType",
    "WITH_POKEMON_CP_LIMIT": "withPokemonCpLimit",
    "POKEMON_LEVEL_RANGE": "pokemonLevelRange",
    "POKEMON_CAUGHT_TIMESTAMP": "pokemonCaughtTimestamp",
}
_BOUNDS = {
    "withPokemonCpLimit": ("minCp", "maxCp"),
    "pokemonLevelRange": ("minLevel", "maxLevel"),
    "pokemonCaughtTimestamp": ("afterTimestamp", "beforeTimestamp"),
}


def _check(valid):
    if not valid:
        raise ValueError("invalid or unsupported combat league rule")


def _token(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Z0-9_]+", value)


def _selectors(entries):
    # Repeated IDs can designate different forms. A bare ID covers all forms.
    _check(isinstance(entries, list) and entries)
    forms, unrestricted = {}, set()
    for row in entries:
        _check(isinstance(row, dict) and _token(row.get("id"))
               and set(row) in ({"id"}, {"id", "form"}, {"id", "forms"}))
        species = row["id"]
        forms.setdefault(species, set())
        if len(row) == 1:
            unrestricted.add(species)
        else:
            values = [row["form"]] if "form" in row else row["forms"]
            _check(isinstance(values, list) and values and all(map(_token, values)))
            forms[species].update(values)
    return [{"id": s} if s in unrestricted else {"id": s, "forms": sorted(forms[s])}
            for s in sorted(forms)]


def _condition(row):
    _check(isinstance(row, dict) and _token(row.get("type")))
    kind = row["type"]
    if kind == "WITH_UNIQUE_POKEMON":
        _check(set(row) == {"type"})
        return {"type": kind}
    key = _CONDITIONS.get(kind)
    _check(key and set(row) == {"type", key} and isinstance(row[key], dict))
    value = row[key]
    if key in ("pokemonWhiteList", "pokemonBanList"):
        _check(set(value) == {"pokemon"})
        value = {"pokemon": _selectors(value["pokemon"])}
    elif key == "withPokemonType":
        types = value.get("pokemonType")
        _check(set(value) == {"pokemonType"} and isinstance(types, list) and types
               and all(_token(t) and re.fullmatch(r"POKEMON_TYPE_[A-Z]+", t) for t in types))
        value = {"pokemonType": sorted(set(types))}
    else:
        low, high = _BOUNDS[key]
        _check(value and value.keys() <= {low, high})
        if key == "pokemonCaughtTimestamp":
            _check(all(isinstance(t, str) and re.fullmatch(r"[0-9]+", t) for t in value.values()))
        else:
            _check(all(type(v) is int and v > 0 for v in value.values()))
        if low in value and high in value:
            _check(int(value[low]) <= int(value[high]))
    return {"type": kind, key: value}


def normalize_cup(raw: dict) -> dict:
    """Exclude display assets and player unlock requirements from Pokémon rules."""
    _check(isinstance(raw, dict) and ("pokemonCondition" in raw or "bannedPokemon" in raw))
    banned, conditions = raw.get("bannedPokemon", []), raw.get("pokemonCondition", [])
    _check(isinstance(banned, list) and all(map(_token, banned)) and isinstance(conditions, list))
    rules = sorted(map(_condition, conditions), key=lambda r: r["type"])
    _check(len({r["type"] for r in rules}) == len(rules))
    cup = {"bannedPokemon": sorted(set(banned)), "pokemonCondition": rules}
    for key in ("enabled", "allowTempEvos", "leagueType", "pokemonCount"):
        if key in raw:
            v = raw[key]
            if key == "leagueType":
                _check(_token(v))
            elif key == "pokemonCount":
                _check(type(v) is int and v > 0)
            else:
                _check(type(v) is bool)
            cup[key] = v
    return cup


def eligible_ids(cup: dict, pokemon: dict) -> set[str]:
    """Match only species, form and typing. No specimen or team legality claim."""
    banned = set(cup["bannedPokemon"])
    result = {k for k, mon in pokemon.items() if mon["pokemonId"] not in banned}
    for rule in cup["pokemonCondition"]:
        if "withPokemonType" in rule:
            types = set(rule["withPokemonType"]["pokemonType"])
            result = {k for k in result if pokemon[k]["type"] in types or pokemon[k].get("type2") in types}
        for key in ("pokemonWhiteList", "pokemonBanList"):
            if key in rule:
                forms = {r["id"]: r.get("forms") for r in rule[key]["pokemon"]}
                matches = {k for k in result if (s := pokemon[k]["pokemonId"]) in forms
                           and (forms[s] is None or pokemon[k].get("form", "FORM_UNSET") in forms[s])}
                result = matches if key == "pokemonWhiteList" else result - matches
    return result

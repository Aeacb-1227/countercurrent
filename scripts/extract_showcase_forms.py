#!/usr/bin/env python3
"""Extract per-form Showcase size baselines from a Pokémon GO Game Master dump.

The pinned PvPoke Game Master used for battles does not carry Pokédex height,
weight, or size-class bounds. Showcase scoring needs those fields, so this
script writes a compact reviewed snapshot under data/reference/.

Usage:
  python scripts/extract_showcase_forms.py --game-master /path/to/latest.json
"""
from __future__ import annotations

import argparse
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
PVPOKE = ROOT / "data/pvpoke/gamemaster.json"
OUTPUT = ROOT / "data/reference/showcase_forms.json"

# Contest coefficients from CONTEST_SETTINGS.pokemonSize. The XXL bonus is not
# stored as 178 in that template; community reverse-engineering uses 7300/41.
HEIGHT_COEFFICIENT = 800.0
WEIGHT_COEFFICIENT = 150.0
IV_COEFFICIENT = 50.0
XXL_BONUS = 7300 / 41

_FORM_TOKEN = {
    "ALOLA": "alolan",
    "GALARIAN": "galarian",
    "GALARIAN_STANDARD": "galarian_standard",
    "GALARIAN_ZEN": "galarian_zen",
    "HISUIAN": "hisuian",
    "PALDEA_COMBAT": "paldea_combat",
    "PALDEA_BLAZE": "paldea_blaze",
    "PALDEA_AQUA": "paldea_aqua",
    "ORIGIN": "origin",
    "ALTERED": "altered",
    "THERIAN": "therian",
    "INCARNATE": "incarnate",
    "UNBOUND": "unbound",
    "CONFINED": "confined",
    "BLACK": "black",
    "WHITE": "white",
    "SUNNY": "sunny",
    "RAINY": "rainy",
    "SNOWY": "snowy",
    "A": "armored",
    "ATTACK": "attack",
    "DEFENSE": "defense",
    "SPEED": "speed",
    "PLANT": "plant",
    "SANDY": "sandy",
    "TRASH": "trash",
    "SKY": "sky",
    "LAND": "land",
    "ORDINARY": "ordinary",
    "RESOLUTE": "resolute",
    "ARIA": "aria",
    "PIROUETTE": "pirouette",
    "MIDDAY": "midday",
    "MIDNIGHT": "midnight",
    "DUSK": "dusk",
    "MALE": "male",
    "FEMALE": "female",
    "SMALL": "small",
    "AVERAGE": "average",
    "LARGE": "large",
    "SUPER": "super",
    "TWO": "two_segment",
    "THREE": "three_segment",
    "FAMILY_OF_THREE": "family_of_three",
    "FAMILY_OF_FOUR": "family_of_four",
    "ICE_RIDER": "ice_rider",
    "SHADOW_RIDER": "shadow_rider",
    "SINGLE_STRIKE": "single_strike",
    "RAPID_STRIKE": "rapid_strike",
    "BAILE": "baile",
    "POM_POM": "pom_pom",
    "POMPOM": "pom_pom",
    "PALDEA": "paldean",
    "PALDEA_AQUA": "aqua",
    "PALDEA_BLAZE": "blaze",
    "PALDEA_COMBAT": "combat",
    "TEN_PERCENT": "10",
    "FIFTY_PERCENT": "50",
    "PAU": "pau",
    "SENSU": "sensu",
    "RED_STRIPED": "red_striped",
    "BLUE_STRIPED": "blue_striped",
    "WHITE_STRIPED": "white_striped",
    "AMPED": "amped",
    "LOW_KEY": "low_key",
    "FULL_BELLY": "full_belly",
    "HANGRY": "hangry",
    "ZERO": "zero",
    "HERO": "hero",
    "CURLEY": "curly",
    "CURLY": "curly",
    "DROOPY": "droopy",
    "STRETCHY": "stretchy",
    "TWO_SEGMENT": "two_segment",
    "THREE_SEGMENT": "three_segment",
    "GREEN_PLUMAGE": "green_plumage",
    "BLUE_PLUMAGE": "blue_plumage",
    "YELLOW_PLUMAGE": "yellow_plumage",
    "WHITE_PLUMAGE": "white_plumage",
}


def _load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _dex_from_template(template_id: str) -> int | None:
    match = re.match(r"V(\d+)_POKEMON_", template_id)
    return int(match.group(1)) if match else None


def _title(value: str) -> str:
    return " ".join(part.capitalize() for part in value.replace("-", "_").split("_") if part)


def _pvpoke_index(payload: dict) -> dict[str, dict]:
    return {row["speciesId"]: row for row in payload["pokemon"]}


def _base_ids(pokemon_id: str) -> list[str]:
    compact = pokemon_id.lower()
    ids = [compact]
    # Game Master concatenates some names that PvPoke hyphenates or underscores.
    aliases = {
        "chiyu": "chi_yu",
        "wochien": "wo_chien",
        "chienpao": "chien_pao",
        "tinglu": "ting_lu",
        "walkingwake": "walking_wake",
        "ironleaves": "iron_leaves",
        "gougingfire": "gouging_fire",
        "ragingbolt": "raging_bolt",
        "ironboulder": "iron_boulder",
        "ironcrown": "iron_crown",
        "greattusk": "great_tusk",
        "screamtail": "scream_tail",
        "brutebonnet": "brute_bonnet",
        "fluttermane": "flutter_mane",
        "slitherwing": "slither_wing",
        "sandyshocks": "sandy_shocks",
        "irontreads": "iron_treads",
        "ironbundle": "iron_bundle",
        "ironhands": "iron_hands",
        "ironjugulis": "iron_jugulis",
        "ironmoth": "iron_moth",
        "ironthorns": "iron_thorns",
        "roaringmoon": "roaring_moon",
        "ironvaliant": "iron_valiant",
        "walkingwake": "walking_wake",
        "ironleaves": "iron_leaves",
        "gougingfire": "gouging_fire",
        "ragingbolt": "raging_bolt",
        "ironboulder": "iron_boulder",
        "ironcrown": "iron_crown",
        "nidoranf": "nidoran_female",
        "nidoranma": "nidoran_male",
        "mrmime": "mr_mime",
        "mrrime": "mr_rime",
        "mimejr": "mime_jr",
        "porygonz": "porygon_z",
        "typenull": "type_null",
        "jangmoo": "jangmo_o",
        "hakamoo": "hakamo_o",
        "kommoo": "kommo_o",
        "tapukoko": "tapu_koko",
        "tapulele": "tapu_lele",
        "tapubulu": "tapu_bulu",
        "tapufini": "tapu_fini",
    }
    if compact in aliases:
        ids.append(aliases[compact])
    return ids


def _candidate_ids(pokemon_id: str, form: str | None) -> list[str]:
    bases = _base_ids(pokemon_id)
    if not form or form == f"{pokemon_id}_NORMAL":
        extra = []
        if pokemon_id == "MINIOR":
            extra.append("minior_meteor")
        if pokemon_id == "ZYGARDE":
            extra.append("zygarde")
        return bases + extra
    suffix = form[len(pokemon_id) + 1:] if form.startswith(pokemon_id + "_") else form
    mapped = _FORM_TOKEN.get(suffix, suffix.lower())
    candidates = []
    for base in bases:
        candidates.extend([f"{base}_{mapped}", f"{base}_{suffix.lower()}"])
        if suffix == "ALOLA":
            candidates.append(f"{base}_alola")
        if suffix.endswith("_NORMAL"):
            candidates.append(base)
        if pokemon_id == "MINIOR" and suffix in {"RED", "BLUE", "GREEN", "YELLOW", "ORANGE", "INDIGO", "VIOLET"}:
            candidates.append("minior_core")
        if pokemon_id == "ZYGARDE" and suffix == "FIFTY_PERCENT":
            candidates.append("zygarde")
        if pokemon_id == "ORICORIO" and suffix == "BAILE":
            candidates.append("oricorio_baile")
    seen = []
    for item in candidates:
        if item not in seen:
            seen.append(item)
    return seen


def _resolve_pvpoke(index: dict[str, dict], pokemon_id: str, form: str | None):
    for candidate in _candidate_ids(pokemon_id, form):
        if candidate in index:
            return index[candidate]
    return None


def _display_name(pokemon_id: str, form: str | None, pvpoke: dict | None) -> str:
    if pvpoke:
        return pvpoke["speciesName"]
    pretty = _title(_base_ids(pokemon_id)[-1])
    if not form or form == f"{pokemon_id}_NORMAL":
        return pretty
    suffix = form[len(pokemon_id) + 1:] if form.startswith(pokemon_id + "_") else form
    mapped = _FORM_TOKEN.get(suffix, suffix.lower())
    return f"{pretty} ({_title(mapped)})"


def _form_id(pokemon_id: str, form: str | None, pvpoke: dict | None) -> str:
    if pvpoke:
        return pvpoke["speciesId"]
    base = _base_ids(pokemon_id)[-1]
    if not form or form == f"{pokemon_id}_NORMAL":
        return base
    suffix = form[len(pokemon_id) + 1:] if form.startswith(pokemon_id + "_") else form
    mapped = _FORM_TOKEN.get(suffix, suffix.lower())
    return f"{base}_{mapped}"


def _mega_id(pokemon_id: str, temp_evo_id: str, pvpoke_index: dict[str, dict]) -> tuple[str, str]:
    base = pokemon_id.lower()
    if temp_evo_id.endswith("_MEGA_X"):
        candidate = f"{base}_mega_x"
        label = "Mega X"
    elif temp_evo_id.endswith("_MEGA_Y"):
        candidate = f"{base}_mega_y"
        label = "Mega Y"
    elif "PRIMAL" in temp_evo_id:
        candidate = f"{base}_primal"
        label = "Primal"
    else:
        candidate = f"{base}_mega"
        label = "Mega"
    row = pvpoke_index.get(candidate)
    if row:
        return row["speciesId"], row["speciesName"]
    return candidate, f"{_title(pokemon_id)} ({label})"


def _size_record(settings: dict, size: dict | None) -> dict:
    height = float(settings["pokedexHeightM"])
    weight = float(settings["pokedexWeightKg"])
    if height <= 0 or weight <= 0:
        raise ValueError("Pokédex height and weight must be positive")
    if size and size.get("xxlUpperBound"):
        max_height_class = float(size["xxlUpperBound"]) / height
        xl_upper = float(size["xlUpperBound"]) if size.get("xlUpperBound") is not None else 1.5 * height
        xxl_upper = float(size["xxlUpperBound"])
    else:
        max_height_class = 1.75
        xl_upper = 1.5 * height
        xxl_upper = max_height_class * height
    # Community weight ceiling: max weight variate 1.5 plus (height class - 1).
    max_weight_class = max_height_class + 0.5
    always_xxl = bool(
        size
        and size.get("xxlScaleMultiplier") == 1.0
        and abs(xxl_upper - height) < 1e-9
        and xl_upper < xxl_upper
    )
    never_xxl = bool(size and abs(xl_upper - xxl_upper) < 1e-9 and not always_xxl)
    return {
        "mean_height_m": round(height, 6),
        "mean_weight_kg": round(weight, 6),
        "max_height_class": round(max_height_class, 6),
        "max_weight_class": round(max_weight_class, 6),
        "xl_max_height_m": round(xl_upper, 6),
        "xxl_max_height_m": round(xxl_upper, 6),
        "xxl_rule": "always" if always_xxl else "never" if never_xxl else "height",
    }


def extract(game_master: list, pvpoke: dict, *, source_sha256: str, retrieved: str) -> dict:
    settings = {}
    extended = {}
    dex_by_id = {}
    for item in game_master:
        record = item.get("data") or {}
        template_id = item.get("templateId") or ""
        pokemon = record.get("pokemonSettings")
        if pokemon:
            key = (pokemon["pokemonId"], pokemon.get("form"))
            settings[key] = pokemon
            dex = _dex_from_template(template_id)
            if dex:
                dex_by_id[pokemon["pokemonId"]] = dex
        extra = record.get("pokemonExtendedSettings")
        if extra and extra.get("sizeSettings"):
            extended[(extra.get("uniqueId"), extra.get("form"))] = extra["sizeSettings"]

    pvpoke_index = _pvpoke_index(pvpoke)
    forms = []
    seen_ids = set()

    def add(row: dict):
        if row["id"] in seen_ids:
            return
        seen_ids.add(row["id"])
        forms.append(row)

    for (pokemon_id, form), pokemon in sorted(settings.items(), key=lambda item: (item[0][0], item[0][1] or "")):
        is_normal_dup = bool(form and form.endswith("_NORMAL") and (pokemon_id, None) in settings)
        pvpoke_row = _resolve_pvpoke(pvpoke_index, pokemon_id, None if is_normal_dup else form)
        base = settings.get((pokemon_id, None)) or settings.get((pokemon_id, f"{pokemon_id}_NORMAL"))
        size = extended.get((pokemon_id, form)) or extended.get((pokemon_id, None))
        if form and not is_normal_dup and base:
            base_size = extended.get((pokemon_id, None)) or extended.get((pokemon_id, f"{pokemon_id}_NORMAL"))
            same_size = (
                abs(float(pokemon["pokedexHeightM"]) - float(base["pokedexHeightM"])) < 1e-9
                and abs(float(pokemon["pokedexWeightKg"]) - float(base["pokedexWeightKg"])) < 1e-9
                and size == base_size
            )
            # Keep battle forms even when the baseline matches; drop costumes.
            if same_size and pvpoke_row is None:
                continue
        if not is_normal_dup:
            size_fields = _size_record(pokemon, size)
            dex = (pvpoke_row or {}).get("dex") or dex_by_id.get(pokemon_id)
            add({
                "id": _form_id(pokemon_id, form, pvpoke_row),
                "name": _display_name(pokemon_id, form, pvpoke_row),
                "dex": dex,
                "pokemon_id": pokemon_id,
                "form": form,
                **size_fields,
            })
        else:
            dex = (pvpoke_row or {}).get("dex") or dex_by_id.get(pokemon_id)

        for override in pokemon.get("tempEvoOverrides") or []:
            height = override.get("averageHeightM")
            weight = override.get("averageWeightKg")
            temp_evo_id = override.get("tempEvoId")
            if not temp_evo_id or height is None or weight is None:
                continue
            mega_id, mega_name = _mega_id(pokemon_id, temp_evo_id, pvpoke_index)
            mega_settings = {
                "pokedexHeightM": float(height),
                "pokedexWeightKg": float(weight),
            }
            # Mega size-class bounds are not published separately; inherit the
            # unevolved form's class ratios against the Mega baseline.
            inherited = None
            if size:
                ratio_xl = float(size["xlUpperBound"]) / float(pokemon["pokedexHeightM"])
                ratio_xxl = float(size["xxlUpperBound"]) / float(pokemon["pokedexHeightM"])
                inherited = {
                    "xlUpperBound": ratio_xl * float(height),
                    "xxlUpperBound": ratio_xxl * float(height),
                }
            add({
                "id": mega_id,
                "name": mega_name,
                "dex": dex,
                "pokemon_id": pokemon_id,
                "form": temp_evo_id,
                **_size_record(mega_settings, inherited),
            })

    forms.sort(key=lambda row: ((row["dex"] or 9999), row["name"].lower(), row["id"]))
    return {
        "schema_version": 1,
        "retrieved": retrieved,
        "source": {
            "name": "PokeMiners Pokémon GO Game Master",
            "url": "https://github.com/PokeMiners/game_masters/blob/master/latest/latest.json",
            "sha256": source_sha256,
            "contest_settings": "CONTEST_SETTINGS.contestScoreCoefficient.pokemonSize",
            "height_field": "pokemonSettings.pokedexHeightM",
            "weight_field": "pokemonSettings.pokedexWeightKg",
            "size_field": "pokemonExtendedSettings.sizeSettings",
            "mega_height_field": "pokemonSettings.tempEvoOverrides.averageHeightM",
            "mega_weight_field": "pokemonSettings.tempEvoOverrides.averageWeightKg",
        },
        "formula": {
            "height_coefficient": HEIGHT_COEFFICIENT,
            "weight_coefficient": WEIGHT_COEFFICIENT,
            "iv_coefficient": IV_COEFFICIENT,
            "iv_divisor": 45,
            "xxl_bonus": XXL_BONUS,
            "xxl_bonus_numerator": 7300,
            "xxl_bonus_denominator": 41,
            "display_height_step_m": 0.01,
            "display_weight_step_kg": 0.01,
            "notes": [
                "Single-species and current per-form relative-size Showcases.",
                "Each regional or alternate form uses its own Pokédex height and weight.",
                "CP is not an input.",
                "Displayed height and weight are rounded; scores use a ±0.005 m / ±0.005 kg range.",
            ],
        },
        "forms": forms,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-master", required=True, type=Path)
    parser.add_argument("--pvpoke", type=Path, default=PVPOKE)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--retrieved", default=date.today().isoformat())
    args = parser.parse_args(argv)
    raw = args.game_master.read_bytes()
    payload = extract(
        json.loads(raw),
        _load_json(args.pvpoke),
        source_sha256=sha256(raw).hexdigest(),
        retrieved=args.retrieved,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2, sort_keys=False) + "\n", encoding="utf-8")
    print(f"Wrote {len(payload['forms'])} Showcase forms to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

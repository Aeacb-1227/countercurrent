"""Stat and moveset classes for one cup. Popularity is not an input.

Objective rows use the CP formula and the pinned shadow multipliers.
Moveset rows use move power, energy, turns, buff chance, and the type chart.
Both are turned into 0–100 scores inside that cup's own pool. Nothing here
reads usage, ranks, or battle logs.

Run ``python -m countercurrent.classification_build --cup <file> --folder <name>``.
"""
from __future__ import annotations

import argparse
from bisect import bisect_left
import csv
import json
from math import ceil
from pathlib import Path

from research_engine.battle_state_core import Move, _effect_vectors, type_effectiveness
from research_engine.pinned_pvpoke_scalars import SHADOW_ATTACK, SHADOW_DEFENSE, STAB
from research_engine.type_chart import TYPES

from .catalog import Catalog, load_reference_cpm
from .cup_config import eligible_species, load_cup
from .iv_analysis import iv_options
from .moveset_dominance import pruned_movesets

ROOT = Path(__file__).resolve().parent.parent
CLASS_ROOT = ROOT / "data" / "classification"


def percentile(value: float, sorted_values: list[float]) -> float:
    """Percent of the pool strictly below ``value``.

    Ties share one score. A one-row pool is 50. The result is 0–100.
    """
    count = len(sorted_values)
    if count <= 1:
        return 50.0
    return 100.0 * bisect_left(sorted_values, value) / (count - 1)


def class_scores(attack_pct: float, bulk_pct: float, defense_pct: float, hp_pct: float) -> dict:
    """Turn stat percentiles into four 0–100 class scores.

    glass cannon: attack percentile is high and bulk percentile is low.
    bulky: bulk percentile is high and attack percentile is low.
    tank: bulk, defense, and HP percentiles are all high.
    balanced: attack and bulk percentiles are close to each other.
    """
    return {
        "glass_cannon_pct": attack_pct * (100.0 - bulk_pct) / 100.0,
        "bulky_pct": bulk_pct * (100.0 - attack_pct) / 100.0,
        "tank_pct": (bulk_pct / 100.0) * (defense_pct / 100.0) * (hp_pct / 100.0) * 100.0,
        "balanced_pct": 100.0 - abs(attack_pct - bulk_pct),
    }


def battle_stats_for_shadow(attack: float, defense: float, hp: int, shadow: bool) -> tuple:
    """Apply the pinned shadow multipliers. CP itself is not changed."""
    battle_attack = attack * (SHADOW_ATTACK if shadow else 1.0)
    battle_defense = defense * (SHADOW_DEFENSE if shadow else 1.0)
    return battle_attack, battle_defense, hp, battle_attack * battle_defense * hp


def coverage_count(move_types) -> int:
    """How many single defending types this moveset hits super-effectively."""
    unique = tuple(dict.fromkeys(move_types))
    count = 0
    for defender in TYPES:
        if any(type_effectiveness(attack, (defender,)) > 1.0 for attack in unique):
            count += 1
    return count


def _move_energy(move) -> int:
    return int(move.energy_cost if hasattr(move, "energy_cost") else move.energy)


def _stab_score(move, species_types) -> float:
    stab = STAB if move.move_type in set(species_types) else 1.0
    return float(move.power) * stab


def charged_move_roles(charged, species_types) -> dict:
    """Name the bait, nuke, coverage, and debuff moves on one charged pair.

    The numbers use the same rules as ``moveset_raw``. ``bait_raw`` is non-zero
    only when the higher-energy move also has the higher power times STAB.
    ``nuke_move`` is the ordinary move with the highest power times STAB.
    A coverage move hits a single type super-effectively that the other
    charged moves do not. A debuff move lowers the opponent's attack or
    defense. The set-level ``buff_raw`` score still includes self-buffs.
    """
    ordinary = [move for move in charged if not getattr(move, "damage_method", None)]
    nuke = None
    nuke_raw = 0.0
    for move in ordinary:
        score = _stab_score(move, species_types)
        if nuke is None or score > nuke_raw or (
            score == nuke_raw and _move_energy(move) > _move_energy(nuke)
        ):
            nuke = move
            nuke_raw = score
    bait = None
    bait_raw = 0.0
    if len(ordinary) >= 2:
        ordered = sorted(ordinary, key=lambda move: (_move_energy(move), move.power, move.move_id))
        cheap, pricey = ordered[0], ordered[-1]
        cheap_score = _stab_score(cheap, species_types)
        pricey_score = _stab_score(pricey, species_types)
        if _move_energy(pricey) > _move_energy(cheap) and pricey_score > cheap_score:
            bait = cheap
            bait_raw = (
                (pricey_score - cheap_score)
                * (_move_energy(pricey) - _move_energy(cheap))
                / _move_energy(cheap)
            )
    se_by_move = {}
    for move in ordinary:
        se_by_move[move.move_id] = {
            defender for defender in TYPES
            if type_effectiveness(move.move_type, (defender,)) > 1.0
        }
    coverage = []
    for move in ordinary:
        others = set()
        for other in ordinary:
            if other.move_id != move.move_id:
                others |= se_by_move[other.move_id]
        if se_by_move[move.move_id] - others:
            coverage.append(move.move_id)
    debuff = []
    for move in charged:
        chance = float(getattr(move, "buff_apply_chance", getattr(move, "chance", 0.0)) or 0.0)
        if chance <= 0:
            continue
        if isinstance(move, Move):
            _self, opp = _effect_vectors(move)
        else:
            opp = (getattr(move, "opp_attack", 0), getattr(move, "opp_defense", 0))
        if opp[0] < 0 or opp[1] < 0:
            debuff.append(move.move_id)
    return {
        "bait_move": "" if bait is None else bait.move_id,
        "nuke_move": "" if nuke is None else nuke.move_id,
        "coverage_moves": tuple(coverage),
        "debuff_moves": tuple(debuff),
        "bait_raw": bait_raw,
        "nuke_raw": nuke_raw,
    }


def moveset_raw(fast: Move, charged: tuple[Move, ...], species_types,
                attack_pct: float, bulk_pct: float) -> dict:
    """Raw role features. The cup builder turns these into percentiles."""
    types = set(species_types)
    fast_stab = STAB if fast.move_type in types else 1.0
    fast_dpt = fast.power * fast_stab / fast.turns
    fast_ept = fast.energy_gain / fast.turns
    ordinary = [move for move in charged if not move.damage_method]
    cheapest = min((_move_energy(move) for move in ordinary), default=0)
    spam_raw = (fast_ept / cheapest) if cheapest else 0.0
    roles = charged_move_roles(charged, species_types)
    nuke_raw = roles["nuke_raw"]
    bait_raw = roles["bait_raw"]
    buff_raw = 0.0
    for move in charged:
        if move.buff_apply_chance <= 0:
            continue
        self_vec, opp_vec = _effect_vectors(move)
        helpful = max(0, self_vec[0]) + max(0, self_vec[1]) + max(0, -opp_vec[0]) + max(0, -opp_vec[1])
        harmful = max(0, -self_vec[0]) + max(0, -self_vec[1])
        buff_raw += move.buff_apply_chance * helpful - move.buff_apply_chance * harmful
    move_types = [fast.move_type, *[move.move_type for move in charged]]
    covered = coverage_count(move_types)
    pressure = fast_dpt * fast_ept
    turns_to_charge = ceil(cheapest / fast.energy_gain) * fast.turns if fast.energy_gain and cheapest else 0
    return {
        "fast_dpt": fast_dpt,
        "fast_ept": fast_ept,
        "turns_to_cheapest_charge": turns_to_charge,
        "spam_raw": spam_raw,
        "nuke_raw": nuke_raw,
        "bait_raw": bait_raw,
        "bait_move": roles["bait_move"],
        "nuke_move": roles["nuke_move"],
        "coverage_moves": "/".join(roles["coverage_moves"]),
        "debuff_moves": "/".join(roles["debuff_moves"]),
        "buff_raw": buff_raw,
        "coverage_raw": covered,
        "fast_pressure_raw": pressure,
        "lead_raw": pressure * (0.25 + bulk_pct / 100.0),
        "safe_swap_raw": (bulk_pct / 100.0) * (covered + 1),
        "closer_raw": nuke_raw * (attack_pct / 100.0),
        "special_damage": any(move.damage_method for move in charged) or bool(fast.damage_method),
    }


def _iv_key(pokemon, max_level, cp_cap):
    base = pokemon["baseStats"]
    return (
        base["atk"], base["def"], base["hp"], float(pokemon.get("levelFloor") or 1),
        cp_cap, float(max_level),
    )


def _spread(summary):
    stats = summary.top_stat_product
    attack = summary.top_attack
    bulk = summary.top_defense_hp
    if stats is None:
        return None
    return {
        "level": stats.level,
        "ivs": list(stats.ivs),
        "cp": stats.cp,
        "attack": stats.attack,
        "defense": stats.defense,
        "hp": stats.hp,
        "stat_product": stats.stat_product,
        "max_attack_ivs": list(attack.ivs) if attack else [],
        "max_attack_attack": attack.attack if attack else None,
        "max_bulk_ivs": list(bulk.ivs) if bulk else [],
        "max_bulk_product": (bulk.defense * bulk.hp) if bulk else None,
    }


def build_classification(catalog, cup, cpms, *, progress=False):
    species, counts = eligible_species(catalog, cup)
    cache = {}

    def spreads(pokemon):
        found = {}
        for max_level in (50.0, 51.0):
            key = _iv_key(pokemon, max_level, cup.cp_cap)
            if key not in cache:
                try:
                    cache[key] = iv_options(
                        pokemon, cpms, cp_cap=cup.cp_cap, max_level=max_level, top_n=1,
                    )
                except ValueError:
                    cache[key] = None
            summary = cache[key]
            found[max_level] = None if summary is None else _spread(summary)
        return found

    rows = []
    for index, pokemon in enumerate(species, start=1):
        if progress and index % 200 == 0:
            print(f"stats {index} of {len(species)}", flush=True)
        pair = spreads(pokemon)
        primary = pair[50.0]
        if primary is None:
            continue
        tags = set(pokemon.get("tags") or ())
        shadow = "shadow" in tags
        battle = battle_stats_for_shadow(primary["attack"], primary["defense"], primary["hp"], shadow)
        level51 = pair[51.0]
        rows.append({
            "pokemon": pokemon,
            "shadow": shadow,
            "purified": "purified" in tags,
            "form_change": bool(pokemon.get("formChange")),
            "l50": primary,
            "l51": level51,
            "battle_attack": battle[0],
            "battle_defense": battle[1],
            "battle_hp": battle[2],
            "battle_product": battle[3],
            "bulk": battle[1] * battle[2],
        })
    attacks = sorted(row["battle_attack"] for row in rows)
    defenses = sorted(row["battle_defense"] for row in rows)
    hps = sorted(row["battle_hp"] for row in rows)
    bulks = sorted(row["bulk"] for row in rows)
    products = sorted(row["battle_product"] for row in rows)
    species_rows = []
    by_id = {}
    for row in rows:
        attack_pct = percentile(row["battle_attack"], attacks)
        defense_pct = percentile(row["battle_defense"], defenses)
        hp_pct = percentile(row["battle_hp"], hps)
        bulk_pct = percentile(row["bulk"], bulks)
        product_pct = percentile(row["battle_product"], products)
        scores = class_scores(attack_pct, bulk_pct, defense_pct, hp_pct)
        pokemon = row["pokemon"]
        record = {
            "cup_id": cup.cup_id,
            "species_id": pokemon["speciesId"],
            "species_name": pokemon.get("speciesName") or pokemon["speciesId"],
            "dex": pokemon.get("dex"),
            "types": "/".join(typing for typing in pokemon.get("types") or () if typing != "none"),
            "shadow": row["shadow"],
            "purified": row["purified"],
            "form_change": row["form_change"],
            "l50_level": row["l50"]["level"],
            "l50_iv_atk": row["l50"]["ivs"][0],
            "l50_iv_def": row["l50"]["ivs"][1],
            "l50_iv_hp": row["l50"]["ivs"][2],
            "l50_cp": row["l50"]["cp"],
            "l50_attack": row["l50"]["attack"],
            "l50_defense": row["l50"]["defense"],
            "l50_hp": row["l50"]["hp"],
            "l50_stat_product": row["l50"]["stat_product"],
            "l50_battle_attack": row["battle_attack"],
            "l50_battle_defense": row["battle_defense"],
            "l50_battle_hp": row["battle_hp"],
            "l50_battle_stat_product": row["battle_product"],
            "l51_level": None if row["l51"] is None else row["l51"]["level"],
            "l51_iv_atk": None if row["l51"] is None else row["l51"]["ivs"][0],
            "l51_iv_def": None if row["l51"] is None else row["l51"]["ivs"][1],
            "l51_iv_hp": None if row["l51"] is None else row["l51"]["ivs"][2],
            "l51_cp": None if row["l51"] is None else row["l51"]["cp"],
            "l51_attack": None if row["l51"] is None else row["l51"]["attack"],
            "l51_defense": None if row["l51"] is None else row["l51"]["defense"],
            "l51_hp": None if row["l51"] is None else row["l51"]["hp"],
            "l51_stat_product": None if row["l51"] is None else row["l51"]["stat_product"],
            "attack_percentile": attack_pct,
            "defense_percentile": defense_pct,
            "hp_percentile": hp_pct,
            "bulk_percentile": bulk_pct,
            "stat_product_percentile": product_pct,
            **scores,
            "max_attack_ivs": "/".join(str(part) for part in row["l50"]["max_attack_ivs"]),
            "max_bulk_ivs": "/".join(str(part) for part in row["l50"]["max_bulk_ivs"]),
            "needs_xl": row["l50"]["level"] > 40,
            "cmp_note": (
                "Higher Attack wins Charged Attack priority. An exact Attack tie "
                "is unverified; this file does not invent a tie-break."
            ),
        }
        species_rows.append(record)
        by_id[record["species_id"]] = record

    moveset_rows = []
    dominated_rows = []
    for index, pokemon in enumerate(species, start=1):
        sid = pokemon["speciesId"]
        if sid not in by_id:
            continue
        if progress and index % 200 == 0:
            print(f"moves {index} of {len(species)}", flush=True)
        sets = catalog.move_sets(sid, include_one_charge_variants=True)
        kept, dropped = pruned_movesets(sets, catalog.moves)
        for item in dropped:
            dominated_rows.append({
                "cup_id": cup.cup_id,
                "species_id": sid,
                "fast_move": item["fast_move"],
                "charged_moves": "/".join(item["charged_moves"]),
                "reason": item["reason"],
            })
        species_row = by_id[sid]
        for moveset in kept:
            fast = Move.from_gm(catalog.moves[moveset.fast_move])
            charged = tuple(Move.from_gm(catalog.moves[move]) for move in moveset.charged_moves)
            raw = moveset_raw(
                fast, charged, pokemon.get("types") or (),
                species_row["attack_percentile"], species_row["bulk_percentile"],
            )
            moveset_rows.append({
                "cup_id": cup.cup_id,
                "species_id": sid,
                "fast_move": moveset.fast_move,
                "charged_moves": "/".join(moveset.charged_moves),
                "elite_moves": "/".join(moveset.elite_moves),
                "legacy_moves": "/".join(moveset.legacy_moves),
                "shadow": species_row["shadow"],
                "purified": species_row["purified"],
                "form_change": species_row["form_change"],
                "special_damage": raw["special_damage"],
                **{key: raw[key] for key in raw if key != "special_damage"},
                "l50_level": species_row["l50_level"],
                "l50_ivs": f"{species_row['l50_iv_atk']}/{species_row['l50_iv_def']}/{species_row['l50_iv_hp']}",
                "l50_cp": species_row["l50_cp"],
                "needs_xl": species_row["needs_xl"],
                "cmp_battle_attack": species_row["l50_battle_attack"],
                "cmp_note": species_row["cmp_note"],
                "high_attack_ivs": species_row["max_attack_ivs"],
                "high_bulk_ivs": species_row["max_bulk_ivs"],
                "commonly_known_moveset": "unverified",
                "commonly_known_source": "",
            })
    _attach_role_percentiles(moveset_rows)
    return {
        "exclusion_counts": counts,
        "species_rows": species_rows,
        "moveset_rows": moveset_rows,
        "dominated_rows": dominated_rows,
    }


_ROLE_FIELDS = (
    "spam_raw", "nuke_raw", "bait_raw", "buff_raw", "coverage_raw",
    "fast_pressure_raw", "lead_raw", "safe_swap_raw", "closer_raw",
)


def _attach_role_percentiles(rows: list[dict]) -> None:
    pools = {field: sorted(row[field] for row in rows) for field in _ROLE_FIELDS}
    rename = {
        "spam_raw": "spam_pct",
        "nuke_raw": "nuke_pct",
        "bait_raw": "shield_bait_pct",
        "buff_raw": "buff_debuff_pct",
        "coverage_raw": "coverage_pct",
        "fast_pressure_raw": "fast_pressure_pct",
        "lead_raw": "lead_pct",
        "safe_swap_raw": "safe_swap_pct",
        "closer_raw": "closer_pct",
    }
    for row in rows:
        for field, score_name in rename.items():
            row[score_name] = percentile(row[field], pools[field])


def _write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def spot_checks(catalog, cup, result) -> list[dict]:
    """Fixed checks a person can re-read. Each one is pass or fail."""
    species = {row["species_id"]: row for row in result["species_rows"]}
    moves = result["moveset_rows"]
    dominated_keys = {
        (row["species_id"], row["fast_move"], row["charged_moves"])
        for row in result["dominated_rows"]
    }
    role_keys = {
        (row["species_id"], row["fast_move"], row["charged_moves"])
        for row in moves
    }
    checks = []

    def add(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    add("species rows exist", len(species) >= 1, f"{len(species)} species")
    add("moveset rows exist", len(moves) > len(species), f"{len(moves)} movesets")
    if cup.cup_id in {"2026-go-laic", "open-great-league"}:
        add("full cup has a wide species pool", len(species) > 100, f"{len(species)} species")
    add(
        "every rank-1 CP is at or under the cap",
        all(row["l50_cp"] <= cup.cp_cap and (row["l51_cp"] is None or row["l51_cp"] <= cup.cp_cap)
            for row in species.values()),
        f"cap {cup.cp_cap}",
    )
    add(
        "levels are half-levels",
        all(abs(row["l50_level"] * 2 - round(row["l50_level"] * 2)) < 1e-9 for row in species.values()),
        "level 50 cap spreads",
    )
    add(
        "percentiles stay inside 0 to 100",
        all(0 <= row[field] <= 100 for row in species.values()
            for field in ("attack_percentile", "bulk_percentile", "glass_cannon_pct", "balanced_pct")),
        "species class scores",
    )
    add(
        "battle stat product is attack times defense times HP",
        all(abs(row["l50_battle_stat_product"] - row["l50_battle_attack"] * row["l50_battle_defense"] * row["l50_battle_hp"]) < 1e-6
            for row in species.values()),
        "shadow-adjusted product",
    )
    add(
        "XL flag matches level above 40",
        all(row["needs_xl"] == (row["l50_level"] > 40) for row in species.values()),
        "needs_xl",
    )
    add(
        "commonly known moves are unverified",
        all(row["commonly_known_moveset"] == "unverified" and row["commonly_known_source"] == "" for row in moves),
        "no popularity column was filled in",
    )
    add(
        "dominated sets are not also scored",
        dominated_keys.isdisjoint(role_keys),
        f"{len(dominated_keys)} dropped sets",
    )
    if "venusaur" in catalog.species:
        add("Venusaur is in this 1500 cup when its types are legal",
            (cup.cup_id != "2026-go-laic" and cup.cup_id != "open-great-league") or "venusaur" in species,
            "venusaur")
    if cup.cup_id == "2026-go-laic":
        add("Charizard is banned by its Fire type", "charizard" not in species, "charizard")
        add("Galarian Corsola is name-banned", "corsola_galarian" not in species, "corsola_galarian")
        add("Ordinary Corsola stays legal", "corsola" in species, "corsola")
    if cup.cup_id == "open-great-league":
        add("Charizard is legal in open Great League", "charizard" in species, "charizard")
        add("Mega Charizard is not in open Great League", "charizard_mega_x" not in species, "charizard_mega_x")
    pair = None
    for sid, row in species.items():
        if sid.endswith("_shadow") and sid.removesuffix("_shadow") in species:
            pair = (species[sid.removesuffix("_shadow")], row)
            break
    if pair is not None:
        normal, shadow = pair
        ratio = shadow["l50_battle_attack"] / normal["l50_battle_attack"] if normal["l50_battle_attack"] else 0
        add(
            "Shadow Attack is the pinned 1.2 multiplier",
            abs(ratio - SHADOW_ATTACK) < 1e-6 and shadow["l50_cp"] == normal["l50_cp"],
            f"{shadow['species_id']} / {normal['species_id']} ratio {ratio:.5f}",
        )
    sample = next(iter(species.values()))
    recomputed = class_scores(
        sample["attack_percentile"], sample["bulk_percentile"],
        sample["defense_percentile"], sample["hp_percentile"],
    )
    add(
        "class formula matches the stored glass-cannon score",
        abs(recomputed["glass_cannon_pct"] - sample["glass_cannon_pct"]) < 1e-9,
        sample["species_id"],
    )
    return checks


def write_league(catalog, cup, cpms, folder: Path, *, cup_file: str, progress=False) -> dict:
    result = build_classification(catalog, cup, cpms, progress=progress)
    folder.mkdir(parents=True, exist_ok=True)
    _write_csv(folder / "species_stats.csv", result["species_rows"])
    _write_csv(folder / "moveset_roles.csv", result["moveset_rows"])
    _write_csv(folder / "dominated_movesets.csv", result["dominated_rows"])
    checks = spot_checks(catalog, cup, result)
    manifest = {
        "cup_id": cup.cup_id,
        "cup_file": cup_file,
        "cp_cap": cup.cp_cap,
        "species_rows": len(result["species_rows"]),
        "moveset_rows": len(result["moveset_rows"]),
        "dominated_rows": len(result["dominated_rows"]),
        "exclusion_counts": result["exclusion_counts"],
        "checks": checks,
    }
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    if folder.parent.resolve() == CLASS_ROOT.resolve():
        _refresh_index_and_checks()
    return manifest


def _refresh_index_and_checks() -> None:
    leagues = {}
    sections = ["# Classification checks", "",
                "Generated with the files. A failing line means do not trust that folder.",
                ""]
    if not CLASS_ROOT.is_dir():
        return
    for folder in sorted(path for path in CLASS_ROOT.iterdir() if path.is_dir()):
        manifest_path = folder / "manifest.json"
        if not manifest_path.is_file():
            continue
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        leagues[folder.name] = {
            "cup_id": manifest["cup_id"],
            "cup_file": manifest["cup_file"],
            "cp_cap": manifest["cp_cap"],
            "species_stats": f"data/classification/{folder.name}/species_stats.csv",
            "moveset_roles": f"data/classification/{folder.name}/moveset_roles.csv",
            "dominated_movesets": f"data/classification/{folder.name}/dominated_movesets.csv",
        }
        sections.append(f"## {folder.name}")
        sections.append("")
        sections.append(
            f"Cup `{manifest['cup_id']}` from `{manifest['cup_file']}`, cap {manifest['cp_cap']}. "
            f"Species rows: {manifest['species_rows']}. "
            f"Moveset rows: {manifest['moveset_rows']}. "
            f"Dominated rows: {manifest['dominated_rows']}."
        )
        sections.append("")
        for index, check in enumerate(manifest["checks"], start=1):
            mark = "pass" if check["ok"] else "FAIL"
            sections.append(f"{index}. {mark}: {check['name']} — {check['detail']}")
        sections.append("")
    CLASS_ROOT.mkdir(parents=True, exist_ok=True)
    (CLASS_ROOT / "index.json").write_text(
        json.dumps({"schema": 1, "leagues": leagues}, indent=2) + "\n", encoding="utf-8")
    (CLASS_ROOT / "CHECKS.md").write_text("\n".join(sections) + "\n", encoding="utf-8")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Write one cup's classification tables")
    parser.add_argument("--cup", required=True)
    parser.add_argument("--folder", required=True, help="Folder name under data/classification")
    args = parser.parse_args(argv)
    cup = load_cup(args.cup)
    catalog = Catalog.pinned()
    manifest = write_league(
        catalog, cup, load_reference_cpm(), CLASS_ROOT / args.folder,
        cup_file=str(Path(args.cup).as_posix()), progress=True,
    )
    failed = [check for check in manifest["checks"] if not check["ok"]]
    print(
        f"{manifest['species_rows']} species, {manifest['moveset_rows']} movesets, "
        f"{manifest['dominated_rows']} dominated"
    )
    if failed:
        print("FAILED CHECKS:")
        for check in failed:
            print(f"- {check['name']}: {check['detail']}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

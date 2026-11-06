"""Deterministic *1v1 screens*, not complete-team GBL win probabilities.

The usage CSV reports Pokémon, not loadouts or opponent teams. Each source-first
opponent loadout is explicitly hypothetical. Two already-fainted bench slots let
the native three-member engine resolve an actual one-on-one battle.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from dataclasses import replace
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.experiments import POLICIES, modeled_member, parse_build, parse_team
from countercurrent.rulesets import require_released, ruleset_preflight
from research_engine.battle_state_core import SpecialMechanicRequired
from research_engine.ordinary_team_battle import SideState, run_battle

META_CSV = ROOT / "data/meta/2026-11-06-public-usage-snapshot.csv"
DEFAULT_TEAM = [
    {"species_id": "altaria", "fast_move": "DRAGON_BREATH",
     "charged_moves": ["MOONBLAST", "FLAMETHROWER"], "ivs": [0, 9, 4]},
    {"species_id": "corsola_galarian", "fast_move": "ASTONISH",
     "charged_moves": ["NIGHT_SHADE", "POWER_GEM"], "ivs": [10, 14, 15]},
    {"species_id": "melmetal", "fast_move": "THUNDER_SHOCK",
     "charged_moves": ["DOUBLE_IRON_BASH", "DYNAMIC_PUNCH"], "ivs": [2, 11, 0]},
]
SHIELDS = (0, 1, 2)
RULESET_INPUT = {"format_id": "great-mega", "ruleset_id": "mega_great_1500_v1"}


def top_opponents(path: Path, limit: int = 30) -> list[tuple[str, int]]:
    """Stable usage ordering within the 2000+ Great Mega *meta* count slice."""
    with path.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        required = {"source", "league", "cup", "rating_floor", "section",
                    "pokemon", "value", "value_kind"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError("Not a public-usage snapshot CSV")
        entries = []
        seen = set()
        for row in reader:
            if (row["source"], row["league"], row["cup"], row["rating_floor"],
                    row["section"], row["value_kind"]) != (
                    "GO Battle Log", "great", "Mega", "2000", "meta", "count"):
                continue
            name = row["pokemon"].strip()
            if name in seen or not name or "/" in name or "+" in name or name == "?":
                raise ValueError("Duplicate or non-species meta entry: " + name)
            seen.add(name)
            count = int(row["value"])
            if count < 0:
                raise ValueError("Negative meta count")
            entries.append((name, count))
    if not entries:
        raise ValueError("No Great Mega rating-floor-2000 meta counts in CSV")
    return sorted(entries, key=lambda item: -item[1])[:limit]


def source_first_build(catalog: Catalog, species_id: str):
    """A reproducible assumption, deliberately NOT a recommended/observed set."""
    p = catalog.species[species_id]
    return parse_build(catalog, {
        "species_id": species_id,
        "fast_move": p["fastMoves"][0],
        "charged_moves": p["chargedMoves"][:2],
    })


def solo_side(member, shields: int) -> SideState:
    """Keep only one living member in the native 3v3 state machine."""
    fainted = replace(member, combatant=replace(member.combatant, hp=0))
    return SideState((member, fainted, fainted), shields=shields)


def duel(catalog, own, enemy, cpms, ruleset, shields: int) -> str:
    """W/L/D/? for both deterministic CMP-tie branches."""
    try:
        a = solo_side(modeled_member(catalog, own, cpms, ruleset=ruleset), shields)
        b = solo_side(modeled_member(catalog, enemy, cpms, ruleset=ruleset), shields)
        outcomes = []
        for cmp_tie in ("a", "b"):
            record = run_battle(
                a, b, replace(POLICIES["typed_pressure_protect"], cmp_tie=cmp_tie),
                POLICIES["typed_pressure_protect"], chance_seed=0,
                max_turns=900, fresh_battle=True,
            )
            if record.reason == "faint":
                outcomes.append({"a": "W", "b": "L", None: "D"}[record.winner])
            else:
                outcomes.append("?")
        return "".join(outcomes)
    except SpecialMechanicRequired:
        return "??"


def screen(catalog, team, opponents, *, cpms=None):
    cpms = cpms if cpms is not None else load_reference_cpm()
    ruleset = ruleset_preflight(RULESET_INPUT, catalog=catalog)
    require_released(catalog, [m.species_id for m in team] +
                     [sid for sid, _ in opponents], "source_released", context="1v1 screen")
    rows = []
    for sid, count in opponents:
        enemy = source_first_build(catalog, sid)
        cells = tuple(tuple(duel(catalog, own, enemy, cpms, ruleset, shields)
                            for own in team) for shields in SHIELDS)
        counts = Counter("".join("".join(group) for group in cells))
        rows.append({"pokemon": sid, "usage": count, "cells": cells, "counts": counts})
    return rows


def render(rows) -> str:
    out = [
        "Great Mega / GO Battle Log / rating floor 2000 / meta counts (2026-11-06 snapshot)",
        "1v1 only. A=Altaria, C=Galarian Corsola, M=Melmetal; each pair is CMP a/b.",
        "Opponents: FIRST source-listed Fast and first TWO source-listed Charged Attacks;",
        "reference CP<=1500 IVs/level, not observed kits, not PvPoke recommendations.",
        "Both sides: same shield count; typed_pressure_protect; fresh 0-energy starts.",
        "W=win L=loss D=double KO ?=unsupported or unfinished; not a 3v3 team win rate.",
        "",
        f"{'Opponent':<23} {'Used':>4} {'0-0 (A/C/M)':<13} {'1-1 (A/C/M)':<13} {'2-2 (A/C/M)':<13} W-L-D-?",
    ]
    for row in rows:
        cells = [" / ".join(group) for group in row["cells"]]
        c = row["counts"]
        summary = "-".join(str(c[k]) for k in "WLD?")
        out.append(f"{row['pokemon']:<23} {row['usage']:>4} {cells[0]:<13} "
                   f"{cells[1]:<13} {cells[2]:<13} {summary}")
    complete = [row for row in rows if row["counts"]["?"] == 0]
    worst = sorted(complete, key=lambda row: (
        row["counts"]["W"], row["counts"]["D"], -row["counts"]["L"],
        -row["usage"], row["pokemon"]))[:5]
    out.append("")
    out.append("Five worst *fully resolved* opponent screens (fewest 1v1 wins of 18):")
    for index, row in enumerate(worst, 1):
        c = row["counts"]
        out.append(f"{index}. {row['pokemon']}: {c['W']} W / {c['L']} L / {c['D']} D")
    if len(worst) < 5:
        out.append("Fewer than five opponents resolved all 18 trials; others are unranked.")
    if len(complete) != len(rows):
        out.append(f"Unranked: {len(rows) - len(complete)} opponents have unresolved trials.")
    out.append("All rankings describe fixed hypothetical 1v1s, not live odds or team alignment.")
    return "\n".join(out)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--meta-csv", type=Path, default=META_CSV)
    parser.add_argument("--team-json", type=Path, help="optional exact 3-member build array")
    args = parser.parse_args(argv)
    catalog = Catalog.pinned()
    supplied = (json.loads(args.team_json.read_text(encoding="utf-8"))
                if args.team_json else DEFAULT_TEAM)
    team = parse_team(catalog, supplied)
    opponents = top_opponents(args.meta_csv)
    print(render(screen(catalog, team, opponents)))


if __name__ == "__main__":
    main()

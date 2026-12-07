"""Run paired Xerneas cohort probes with frozen draws, builds and trace hashes."""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from fractions import Fraction
from itertools import combinations, product
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from countercurrent.catalog import Catalog
from countercurrent.experiments import POLICIES, battle_cell, parse_team, team_json
from scripts import season29_mega_master_calibration as calibration

THREAT = "public_threat_pressure"
XERNEAS = "xerneas"
SEASON = "daydream-destinations"
FIXED_CONTROLS = ("protect_cheap", "typed_pressure_protect", "revealed_matchup_protect")


def variants(catalog):
    base = (THREAT, None, None, None, None)
    probes = {"reference": base, "historical_data": (*base[:4], "historical")}
    for name, shield, charge in (
        ("protect", "protect", "typed_pressure"),
        ("preserve", "preserve", "typed_pressure"),
        ("cheap", "public_threat", "cheap"),
        ("bank", "public_threat", "bank_for_coverage"),
        ("survival", "public_threat", "survival"),
    ):
        policy_id = f"xer_probe_{name}"
        probes[name] = (policy_id, None, None, None, None)
        POLICIES[policy_id] = replace(POLICIES[THREAT], shield=shield, charge=charge)
    for duration in (4000, 8000, 12000):
        probes[f"clock_{duration}"] = (THREAT, duration, None, None, None)
    for slot in range(3):
        probes[f"xerneas_slot_{slot + 1}"] = (THREAT, None, slot, None, None)
    for charges in combinations(sorted(catalog.species[XERNEAS]["chargedMoves"]), 2):
        probes["/".join(charges)] = (THREAT, None, None, charges, None)
    probes["owner_bullet_punch"] = (THREAT, None, None, None, "BULLET_PUNCH")
    probes["owner_dragon_tail"] = (THREAT, None, None, None, "DRAGON_TAIL")
    for control in FIXED_CONTROLS:
        probes[control] = (control, None, None, None, None)
    return probes


def initialize(season, opponents):
    calibration._init(season, {"owner": calibration.OWNER}, opponents)
    variants(calibration.CATALOG)


def evaluate_cell(task):
    scenario, policy, seed, (reply, charge_ms, slot, charges, owner_fast) = task
    catalog = calibration.CATALOG
    own = calibration.TEAMS["owner"]
    foe = calibration.OPPONENTS[scenario]
    if slot is not None or charges is not None:
        rows = team_json(foe)
        index = next(i for i, row in enumerate(rows) if row["species_id"] == XERNEAS)
        row = rows.pop(index)
        if charges is not None:
            row["charged_moves"] = list(charges)
        rows.insert(index if slot is None else slot, row)
        foe = parse_team(catalog, rows)
    if owner_fast:
        rows = team_json(own)
        rows[2 if owner_fast == "BULLET_PUNCH" else 0]["fast_move"] = owner_fast
        own = parse_team(catalog, rows)
    result = battle_cell(
        catalog, own, foe, policy, reply, seed, calibration.BATTLE_CMP_TIE,
        calibration.stress.CAP, calibration.CPMS, ruleset=calibration.RULESET,
        own_replacement="first",
        elapsed_clock_model=(calibration.ElapsedClockModel(charge_ms) if charge_ms is not None else None),
    )
    return result["utility"], calibration.digest(result)


def summarize(rows, weights):
    counts = Counter()
    for scenario, _, _, utility, _ in rows:
        counts[utility] += weights[scenario]
    total = sum(counts.values())
    return {
        "win": counts[1], "loss": counts[0], "tie": counts[.5], "unresolved": counts[None],
        "strict_win_rate": float(Fraction(counts[1], total)),
        "result_sha256": calibration.digest(rows),
    }


def run(workers, seeds, selection, *, full_panel=False):
    catalog = Catalog.pinned(season=SEASON)
    draws = [draw for draw in calibration.frozen.sample600() if full_panel or XERNEAS in draw["species_ids"]]
    weights = Counter(draw["id"] for draw in draws)
    scenarios = sorted(weights)
    builds, exceptions = calibration.frozen.opponent_teams(catalog, draws)
    opponents = {key: team_json(team) for key, team in builds.items()}
    probes = variants(catalog)
    names = list(dict.fromkeys(("reference", *(selection or probes))))
    if full_panel and (not selection or any(name not in FIXED_CONTROLS for name in selection)):
        raise ValueError("Full-panel runs require explicit fixed-control probes")
    cells = list(product(scenarios, calibration.POLICIES, seeds))
    outputs = {}
    for historical in (False, True):
        group = [name for name in names if (probes[name][-1] == "historical") == historical]
        if not group:
            continue
        with ProcessPoolExecutor(workers, initializer=initialize,
                                 initargs=(None if historical else SEASON, opponents)) as pool:
            for name in group:
                tasks = [(*cell, probes[name]) for cell in cells]
                # The historical marker picks the worker catalog only.
                if historical:
                    tasks = [(*cell, (*probes[name][:-1], None)) for cell in cells]
                results = list(pool.map(evaluate_cell, tasks, chunksize=4))
                rows = [(*cell, *result) for cell, result in zip(cells, results, strict=True)]
                outputs[name] = {"overall": summarize(rows, weights), "cells": rows}
                print(f"{name} {outputs[name]['overall']}", file=sys.stderr, flush=True)
    reference = outputs["reference"]["cells"]
    for report in outputs.values():
        rows = report["cells"]
        report["by_player_policy"] = {
            policy: summarize([row for row in rows if row[1] == policy], weights)
            for policy in calibration.POLICIES
        }
        report["paired_transitions"] = [
            [before, after, sum(weights[old[0]] for old, new in zip(reference, rows, strict=True)
                                if old[3] == before and new[3] == after)]
            for before, after in product((0, .5, 1, None), repeat=2) if before != after
        ]
    return dict(seeds=seeds, weights=weights, opponents=opponents, equipment_exceptions=exceptions,
                owner=calibration.OWNER, variants=outputs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--seed", type=int, action="append")
    parser.add_argument("--probe", action="append")
    parser.add_argument("--full-panel", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.write_text(json.dumps(run(args.workers, args.seed or [0], args.probe, full_panel=args.full_panel), indent=2) + "\n")


if __name__ == "__main__":
    main()

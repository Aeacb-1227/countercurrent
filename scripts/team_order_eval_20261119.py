"""Score fixed Master League Mega teams on the frozen 600-draw Nov 19 meta sample.

Port of the team-evaluation method from the results/mega-master-cores-20261119
line (PRs #142, #145, #146) onto the current engine. The sample is the
seed-0 weighted draw of 600 observed teams; each opponent uses PvPoke's
recommended moveset at the pinned rankings commit, 15/15/15, level 50, with
its buddy at 51. Every draw counts once, so duplicate draws share one
battle. Ties count as ties.

    python scripts/team_order_eval_20261119.py --out /tmp/wk-orders.json
"""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import csv
import hashlib
import json
from pathlib import Path
from random import Random
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.experiments import BATTLE_CMP_TIE, POLICIES, battle_cell, parse_team, team_json
from countercurrent.rulesets import ruleset_preflight

META = ROOT / "data/meta"
RANKINGS = ROOT / "data/reference/pvpoke_rankings_mega_10000_d02018e.json"
RANKINGS_SHA256 = "d88abd612aa998599c7ee01aaea4ed5e46b45a708b3171aacf910da9cbe64d2a"
RULESET = dict(format_id="master-mega", ruleset_id="mega_master_uncapped_v1")
DRAWS = 600

WK = dict(species_id="kyurem_white", fast_move="DRAGON_BREATH", charged_moves=["FUSION_FLARE", "ICE_BURN"],
          ivs=[15, 15, 15], level=50.0)
MM = dict(species_id="metagross_mega", fast_move="SHADOW_CLAW", charged_moves=["EARTHQUAKE", "METEOR_MASH"],
          ivs=[15, 15, 15], level=51.0)
PO = dict(species_id="palkia_origin", fast_move="DRAGON_BREATH", charged_moves=["AQUA_TAIL", "SPACIAL_REND"],
          ivs=[15, 15, 15], level=50.0)
ORDERS = {"1_WK_MM_PO": [WK, MM, PO], "2_WK_PO_MM": [WK, PO, MM]}


def _checked(path, expected):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Input SHA-256 mismatch: " + str(path))
    return raw


def sample600():
    """The frozen seed-0 draw; fails unless it reproduces the recorded id sequence."""
    provenance = json.loads((META / "2026-11-19-ml-provenance.json").read_text())
    _checked(META / "2026-11-19-ml-teams.csv", provenance["aggregate_csv_sha256"])
    buckets = {s["id"]: Counter() for s in provenance["sources"]}
    with (META / "2026-11-19-ml-teams.csv").open() as handle:
        for row in csv.DictReader(handle):
            buckets[row["source"]][tuple(row["species_ids"].split("/"))] += int(row["count"])
    weighted = Counter()
    for source in provenance["sources"]:
        rows = buckets[source["id"]]
        total = sum(rows.values())
        for ids, n in rows.items():
            weighted[ids] += source["mass"] * n / total
    scenarios = [dict(id=f"ml-{i:04d}", species_ids=list(ids), source_weight=w)
                 for i, (ids, w) in enumerate(sorted(weighted.items()), 1)]
    sample = Random(0).choices(scenarios, weights=[s["source_weight"] for s in scenarios], k=DRAWS)
    digest = hashlib.sha256(json.dumps([s["id"] for s in sample], separators=(",", ":")).encode()).hexdigest()
    if digest != provenance["sample_id_sequence_sha256"]:
        raise ValueError("Regenerated sample differs from the frozen seed-0 draw")
    return sample


def opponent_teams(catalog, sample):
    rankings = {r["speciesId"]: r for r in json.loads(_checked(RANKINGS, RANKINGS_SHA256))}
    teams, exceptions = {}, []
    for scenario in sample:
        if scenario["id"] in teams:
            continue
        ids = scenario["species_ids"]
        buddy = "palkia_origin" if "palkia_origin" in ids else ids[0]
        rows = []
        for sid in ids:
            moves = rankings[sid]["moveset"]
            charges = [m for m in moves[1:] if m in catalog.species[sid]["chargedMoves"]]
            if len(charges) != 2:
                if sid != "magnezone_shadow" or charges != ["WILD_CHARGE"]:
                    raise ValueError("Recommendation incompatible with pinned engine: " + sid)
                charges = ["WILD_CHARGE", "MIRROR_SHOT"]
                exceptions.append(dict(scenario_id=scenario["id"], species_id=sid,
                                       unavailable_recommendation=moves,
                                       explicit_legal_fallback=[moves[0], *charges]))
            row = dict(species_id=sid, fast_move=moves[0], charged_moves=charges, ivs=[15, 15, 15],
                       level=51.0 if sid == buddy else 50.0)
            if "supermega" in catalog.species[sid].get("tags", ()):
                row["mega_level"] = 4
            rows.append(row)
        teams[scenario["id"]] = parse_team(catalog, rows)
    return teams, exceptions


def _init():
    global CATALOG, CPMS, RULES
    CATALOG, CPMS = Catalog.pinned(), load_reference_cpm()
    RULES = ruleset_preflight(RULESET, catalog=CATALOG)


def _cell(task):
    key, own, opponent, own_policy, opponent_policy = task
    value = battle_cell(CATALOG, parse_team(CATALOG, own), parse_team(CATALOG, opponent),
                        own_policy, opponent_policy, 0, BATTLE_CMP_TIE, 900, CPMS, ruleset=RULES)
    return key, {k: value.get(k) for k in ("utility", "winner", "status", "reason")}


def evaluate(own_policy="whole_battle", opponent_policy="protect_cheap", workers=8, orders=ORDERS):
    if own_policy not in POLICIES or opponent_policy not in POLICIES:
        raise ValueError("Unknown policy")
    _init()
    sample = sample600()
    opponents, exceptions = opponent_teams(CATALOG, sample)
    draws = Counter(s["id"] for s in sample)
    tasks = [(order + "|" + sid, team, team_json(opponents[sid]), own_policy, opponent_policy)
             for order, team in orders.items() for sid in opponents]
    start = time.monotonic()
    with ProcessPoolExecutor(workers, initializer=_init) as pool:
        cells = dict(pool.map(_cell, tasks, chunksize=4))
    summary = {}
    for order in orders:
        rows = {sid: cells[order + "|" + sid] for sid in opponents}
        summary[order] = dict(
            W=sum(draws[s] for s, v in rows.items() if v["winner"] == "a"),
            L=sum(draws[s] for s, v in rows.items() if v["winner"] == "b"),
            T=sum(draws[s] for s, v in rows.items() if v["utility"] is not None and v["winner"] is None),
            unsupported=sorted(s for s, v in rows.items() if v["utility"] is None),
            score=sum(draws[s] * (v["utility"] or 0) for s, v in rows.items()) / DRAWS)
    return dict(summary=summary, draws=dict(draws), distinct_opponents=len(opponents),
                exceptions=exceptions, own_policy=own_policy, opponent_policy=opponent_policy,
                cells=cells, seconds=round(time.monotonic() - start, 1))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--own-policy", default="whole_battle")
    parser.add_argument("--opponent-policy", default="protect_cheap")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    report = evaluate(args.own_policy, args.opponent_policy, args.workers)
    args.out.write_text(json.dumps(report, indent=2, default=list) + "\n")
    print(json.dumps(report["summary"]), report["seconds"], "s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

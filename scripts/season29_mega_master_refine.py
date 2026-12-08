"""Recheck roster finalists with alternate equipment and Best Buddy placement."""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations, product
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from countercurrent.catalog import Catalog
from countercurrent.experiment_cache import dependencies
from scripts import season29_mega_master_roster as search

KELDEO = {"keldeo_ordinary", "keldeo_resolute"}


def one_per_trio(rows, limit):
    selected = {}
    for row in rows:
        trio = frozenset(member["species_id"] for member in row["team"])
        selected.setdefault(trio, row)
        if len(selected) == limit:
            break
    return list(selected.values())


def all_kits(form, build):
    # The battle catalog lists selectable ordinary attacks in the fast and charge
    # pools. Elite/legacy flags describe access to those moves.
    for fast, charges in product(
        dict.fromkeys(form["fastMoves"]),
        combinations(form["chargedMoves"], 2),
    ):
        yield dict(build, fast_move=fast, charged_moves=list(charges))


def variants(catalog, team, buddy_eligible):
    yield team
    for index, member in enumerate(team):
        for replacement in all_kits(catalog.species[member["species_id"]], member):
            yield [*team[:index], replacement, *team[index + 1:]]
        if (member["species_id"] in buddy_eligible and member["level"] == 50
                and all(other["level"] <= 50 for other in team)):
            yield [*team[:index], dict(member, level=51), *team[index + 1:]]


def setup(directory):
    manifest = json.loads((directory / "manifest.json").read_text())
    catalog = Catalog.pinned(season=search.SEASON)
    if manifest["dependencies"] != dependencies(catalog):
        raise ValueError("Dependencies differ from search")
    opponents, _ = search.frozen.opponent_teams(catalog, search.frozen.sample600())
    return catalog, {key: search.calibration.team_json(team) for key, team in opponents.items()}, manifest["draws"]


def collect(teams):
    profiles = []
    keys = {}
    orders = {}
    for team in teams:
        order = []
        for member in team:
            key = json.dumps(member, sort_keys=True)
            if key not in keys:
                keys[key] = len(profiles)
                profiles.append(member)
            order.append(keys[key])
        orders.setdefault(tuple(order), None)
    return profiles, list(orders)


def export(profiles, rows, total, policy=search.OWN_POLICY):
    return [dict(team=[profiles[i] for i in order], wins=w, ties=t, unresolved=u,
                 score=(w + t / 2) / total, policy=policy)
            for order, w, t, u in sorted(rows, key=search.rank)]


def refine(directory, group, workers, roster):
    catalog, opponents, draws = setup(directory)
    prior = json.loads((directory / f"{group}-final.json").read_text())["finalists"]
    kept = one_per_trio(prior, 10 if group == "base" else 2)
    buddy_eligible = set(roster["base"]) | (KELDEO if group == "keldeo" else set())
    profiles, orders = collect(
        team for row in kept for team in variants(catalog, row["team"], buddy_eligible)
    )
    with ProcessPoolExecutor(workers, initializer=search.init, initargs=(opponents, profiles)) as pool:
        subset = tuple(Counter(draws[:24]).items())
        rows = search.score_stage(pool, orders, subset, directory / f"{group}-kit-screen.jsonl")
        picks = [tuple(order) for order in search.survivors(rows, profiles, 25 if group == "base" else 8)]
        weighted = tuple(Counter(draws).items())
        full = search.score_stage(pool, picks, weighted, directory / f"{group}-kit-full.jsonl")
    reference = [dict(row, policy=search.OWN_POLICY) for row in prior] + export(profiles, full, len(draws))
    candidates = sorted(reference, key=lambda row: (-row["score"], -row["wins"]))
    best_by_trio = one_per_trio(candidates, 15 if group == "base" else 4)
    policy_profiles, policy_orders = collect(row["team"] for row in best_by_trio)
    results = []
    with ProcessPoolExecutor(workers, initializer=search.init, initargs=(opponents, policy_profiles)) as pool:
        for policy in search.calibration.POLICIES:
            if policy == search.OWN_POLICY:
                continue
            path = directory / f"{group}-policy-{policy}.jsonl"
            rows = search.score_stage(pool, policy_orders, weighted, path, policy=policy)
            results.extend(export(policy_profiles, rows, len(draws), policy))
    combined = sorted(candidates + results, key=lambda row: (-row["score"], -row["wins"]))
    distinct = {(json.dumps(row["team"], sort_keys=True), row["policy"]): row for row in reversed(combined)}
    finalists = sorted(distinct.values(), key=lambda row: (-row["score"], -row["wins"]))
    (directory / f"{group}-refined.json").write_text(
        json.dumps(dict(kit_screened=len(orders), kit_rescored=len(full),
                        policy_candidates=len(policy_orders), finalists=finalists), indent=2) + "\n")


def threshold(directory, workers):
    _, opponents, draws = setup(directory)
    base = json.loads((directory / "base-refined.json").read_text())["finalists"][0]
    best = json.loads((directory / "keldeo-refined.json").read_text())["finalists"][0]
    result = dict(base=base, best_keldeo=best, levels=[], first_strict_crossing=None)
    if best["score"] >= base["score"]:
        team = best["team"]
        slot = next(i for i, member in enumerate(team) if member["species_id"] in KELDEO)
        member = team[slot]
        top = 50 if any(i != slot and other["level"] > 50 for i, other in enumerate(team)) else 51
        profiles, orders = collect(
            [*team[:slot], dict(member, level=half / 2), *team[slot + 1:]]
            for half in range(30, 2 * top + 1)
        )
        with ProcessPoolExecutor(workers, initializer=search.init, initargs=(opponents, profiles)) as pool:
            weighted = tuple(Counter(draws).items())
            rows = search.score_stage(pool, orders, weighted, directory / "keldeo-levels.jsonl",
                                      policy=best["policy"])
        levels = sorted(export(profiles, rows, len(draws)), key=lambda row: row["team"][slot]["level"])
        result["levels"] = [dict(level=row["team"][slot]["level"], score=row["score"], wins=row["wins"],
                                 ties=row["ties"], unresolved=row["unresolved"]) for row in levels]
        result["first_strict_crossing"] = next(
            (row["level"] for row in result["levels"] if row["score"] > base["score"]), None)
    (directory / "keldeo-threshold.json").write_text(json.dumps(result, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--roster", type=Path, required=True)
    parser.add_argument("--group", action="append", default=[])
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--threshold", action="store_true")
    args = parser.parse_args()
    roster = json.loads(args.roster.read_text())
    for group in args.group:
        print(f"Refining {group}", flush=True)
        refine(args.out, group, args.workers, roster)
    if args.threshold:
        threshold(args.out, args.workers)


if __name__ == "__main__":
    main()

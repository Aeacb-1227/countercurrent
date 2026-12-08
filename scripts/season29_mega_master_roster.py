"""Search a supplied private roster against the PR #171 frozen opponent panel.

Run with a JSON file containing "base" (form IDs to lists of build objects),
"additions" (label to form/build mapping) and "keldeo" (form/build mapping).
Each build supplies IVs, level, fast_move and charged_moves.
"""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations, islice, permutations
import json
from pathlib import Path
from random import Random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from countercurrent.catalog import Catalog
from countercurrent.experiment_cache import dependencies
from countercurrent.experiments import parse_build
from countercurrent.rulesets import is_mega_form, require_released, ruleset_preflight
from scripts import season29_mega_master_calibration as calibration
from scripts import team_order_eval_20261119 as frozen

SEASON = "daydream-destinations"
OWN_POLICY = "revealed_matchup_protect"
OPPONENT_POLICY = "public_threat_pressure"
SEED = 0
STAGES = ((4, 900), (24, 170), (96, 40), (600, None))
KELDEO_STAGES = ((4, 500), (24, 120), (96, 30), (600, None))
ACQUISITION_STAGES = ((4, 350), (24, 90), (96, 24), (600, None))


def init(opponents, builds):
    calibration._init(SEASON, {}, opponents)
    global BUILDS
    BUILDS = [parse_build(calibration.CATALOG, build) for build in builds]


def evaluate(task):
    order, draws, policy, totals = task
    calibration.TEAMS[order] = tuple(BUILDS[index] for index in order)
    wins, ties, unresolved = totals
    for foe, weight in draws:
        value = calibration._cell((order, foe, policy, OPPONENT_POLICY, SEED, None))
        wins += weight * (value == 1)
        ties += weight * (value == .5)
        unresolved += weight * (value is None)
    del calibration.TEAMS[order]
    return order, wins, ties, unresolved


def rank(row):
    order, wins, ties, _ = row
    return -(2 * wins + ties), -wins, tuple(order)


def survivors(rows, builds, limit, per_trio=2):
    count = Counter()
    selected = []
    for row in sorted(rows, key=rank):
        order = row[0]
        trio = tuple(sorted(builds[index]["species_id"] for index in order))
        if count[trio] < per_trio:
            selected.append(order)
            count[trio] += 1
        if len(selected) == limit:
            break
    return selected


def stage_draws(original_draws):
    """Put the first shuffled draw of each of the four commonest leads first."""
    shuffled = list(original_draws)
    Random(29).shuffle(shuffled)
    frequent = Counter(row["species_ids"][0] for row in original_draws).most_common(4)
    indices = [next(i for i, row in enumerate(shuffled) if row["species_ids"][0] == lead)
               for lead, _ in frequent]
    chosen = [shuffled[i] for i in indices]
    return [row["id"] for row in chosen + [row for i, row in enumerate(shuffled) if i not in indices]]


def score_stage(pool, orders, weighted, path, *, policy=OWN_POLICY, prior=None):
    # Retain finished blocks after interruption. Each stage has a single writer.
    rows = [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
    if [tuple(row[0]) for row in rows] != orders[:len(rows)]:
        raise ValueError(f"Saved stage does not match current candidates: {path}")
    prior = prior or {}
    pending = ((order, weighted, policy, prior.get(order, (0, 0, 0)))
               for order in orders[len(rows):])
    with path.open("a") as journal:
        while batch := list(islice(pending, 256)):
            block = list(pool.map(evaluate, batch, chunksize=8))
            journal.writelines(json.dumps(row) + "\n" for row in block)
            journal.flush()
            rows.extend(block)
            if len(rows) % 4096 == 0 or len(rows) == len(orders):
                print(f"  {len(rows)}/{len(orders)} configurations scored", flush=True)
    return rows


def search(request, directory, workers, selected_groups=None):
    directory.mkdir(parents=True, exist_ok=True)
    catalog = Catalog.pinned(season=SEASON)
    rules = ruleset_preflight(frozen.RULESET, catalog=catalog)
    original_draws = frozen.sample600()
    opponent_teams, exceptions = frozen.opponent_teams(catalog, original_draws)
    opponents = {key: calibration.team_json(team) for key, team in opponent_teams.items()}
    draws = stage_draws(original_draws)
    groups = {"base": {}, **request["additions"], "keldeo": request["keldeo"]}
    profiles = []
    profiles_by_id = {}
    for pool in (request["base"], *groups.values()):
        for species, builds in pool.items():
            require_released(catalog, [species], "source_released", context="Roster")
            if len(builds) != 1 or species in profiles_by_id:
                raise ValueError(f"Supply one unique reference build for {species}")
            row = dict(builds[0], species_id=species)
            parse_build(catalog, row)
            profiles_by_id[species] = len(profiles)
            profiles.append(row)
    lookup = {sid: catalog.species[sid] for sid in profiles_by_id}
    base = tuple(sorted(request["base"]))
    plans = {group: STAGES if group == "base" else KELDEO_STAGES if group == "keldeo"
             else ACQUISITION_STAGES for group in groups}
    declared = dict(season=SEASON, ruleset=frozen.RULESET, own_policy=OWN_POLICY,
                    opponent_policy=OPPONENT_POLICY, chance_seed=SEED,
                    draws=draws, stages=plans, opponent_equipment_exceptions=exceptions,
                    profiles=profiles, dependencies=dependencies(catalog))
    manifest = directory / "manifest.json"
    payload = json.dumps(declared, indent=2) + "\n"
    if manifest.exists() and manifest.read_text() != payload:
        raise ValueError("Use a new directory for changed inputs")
    manifest.write_text(payload)

    def legal(trio):
        if len({lookup[sid]["dex"] for sid in trio}) != 3:
            return False
        megas = sum(is_mega_form(lookup[sid]) for sid in trio)
        buddies = sum(profiles[profiles_by_id[sid]]["level"] > 50 for sid in trio)
        return megas <= rules["mega_limit_per_team"] and buddies <= 1

    with ProcessPoolExecutor(workers, initializer=init, initargs=(opponents, profiles)) as pool:
        for group in selected_groups or groups:
            extras = groups[group]
            if extras:
                trios = ((extra, *pair) for extra in extras for pair in combinations(base, 2))
            else:
                trios = combinations(base, 3)
            orders = [
                order for trio in trios if legal(trio)
                for order in permutations(profiles_by_id[sid] for sid in trio)
            ]
            summary = {}
            previous_draws = Counter()
            previous_rows = {}
            for phase, (size, cap) in enumerate(plans[group], 1):
                path = directory / f"{group}-{phase}.jsonl"
                cumulative_draws = Counter(draws[:size])
                weighted = tuple((cumulative_draws - previous_draws).items())
                print(f"{group} stage {phase}: {len(orders)} candidates, {size} cumulative draws", flush=True)
                rows = score_stage(pool, orders, weighted, path, prior=previous_rows)
                previous_draws = cumulative_draws
                previous_rows = {tuple(order): (w, t, u) for order, w, t, u in rows}
                summary[str(size)] = len(rows)
                if cap is not None:
                    orders = [tuple(order) for order in survivors(rows, profiles, cap)]
            final = [dict(team=[profiles[index] for index in order], wins=w, ties=t,
                          unresolved=u, score=(w + t / 2) / len(draws))
                     for order, w, t, u in sorted(rows, key=rank)]
            (directory / f"{group}-final.json").write_text(
                json.dumps(dict(stage_counts=summary, finalists=final), indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--roster", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--group", action="append")
    args = parser.parse_args()
    search(json.loads(args.roster.read_text()), args.out, args.workers, args.group)


if __name__ == "__main__":
    main()

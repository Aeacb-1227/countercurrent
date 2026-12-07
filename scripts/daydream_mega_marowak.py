"""Reproduce the fixed-specimen Season 29 Mega Great League search."""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from functools import lru_cache
import hashlib
from itertools import combinations
import json
from pathlib import Path

from countercurrent.catalog import Catalog, battle_stats, load_reference_cpm
from countercurrent.experiment_cache import engine_fingerprint
from countercurrent.experiments import (
    POLICIES, make_side, modeled_member, modeled_stats, parse_build, parse_team,
    public_rollout_builder, species_key,
)
from countercurrent.public_knowledge import public_combat_options
from countercurrent.rulesets import is_mega_form, require_released, ruleset_preflight
from research_engine.ordinary_team_battle import SideState, run_battle

ROOT = Path(__file__).resolve().parents[1]
BATTERY = ROOT / "examples/daydream-mega-marowak/battery.json"
OWN_POLICY = "team_reserve_pressure"
OPP_POLICY = "revealed_matchup_protect"
SHIELDS = (0, 1, 2)
SEED = 29
_state = None


def prepare(payload):
    catalog = Catalog.pinned(season=payload["season"])
    # The November pin predates the officially launched Super Mega Raid Day.
    # This release correction is local to the requested December search.
    catalog.species["clefable_mega"]["released"] = True
    # The separate December 1 event added a mandatory third move to Mega Slowbro.
    chilling_water_plus = dict(
        catalog.moves["CHILLING_WATER"], moveId="CHILLING_WATER_PLUS",
        name="Chilling Water+", power=45, energy=40, isMegaMove=True,
    )
    catalog.raw["moves"].append(chilling_water_plus)
    catalog.moves["CHILLING_WATER_PLUS"] = chilling_water_plus
    slowbro = catalog.species["slowbro_mega"]
    slowbro["tags"].append("supermega")
    slowbro["extraChargedMoves"] = ["CHILLING_WATER_PLUS"]
    cpms = load_reference_cpm()
    rules = ruleset_preflight(
        {"format_id": "great-mega", "ruleset_id": "mega_great_1500_v1"}, catalog=catalog,
    )
    kits = {row["species_id"]: parse_build(catalog, row) for row in payload["partner_kits"]}
    exact = payload["anchor"]
    anchor = exact["species_id"]
    species = catalog.species[anchor]
    stats = battle_stats(species, tuple(exact["ivs"]), exact["level"], cpms)
    if stats.cp != exact["cp"] or stats.cp > rules["cp_cap"]:
        raise ValueError("Pinned anchor CP does not match the engine")
    anchor_builds = [replace(kits[anchor], ivs=stats.ivs, level=stats.level)]
    for item in catalog.move_sets(anchor, source_released_only=True):
        candidate = replace(anchor_builds[0], fast_move=item.fast_move,
                            charged_moves=tuple(sorted(item.charged_moves)))
        if candidate != anchor_builds[0]:
            anchor_builds.append(candidate)

    require_released(catalog, kits, rules["eligibility_mode"], context="Search pool")
    own = {
        key: modeled_member(catalog, build, cpms, ruleset=rules)
        for key, build in kits.items() if key != anchor
    }
    anchors = [modeled_member(catalog, build, cpms, ruleset=rules) for build in anchor_builds]
    own_stats = {
        key: modeled_stats(catalog.species[key], build, cpms, rules)
        for key, build in kits.items() if key != anchor
    }
    species_keys = {key: species_key(catalog, build) for key, build in kits.items()}
    mega_forms = {key for key in kits if is_mega_form(catalog.species[key])}
    pairs = [
        (a, b) for a, b in combinations(sorted(own), 2)
        if len({species_keys[anchor], species_keys[a], species_keys[b]}) == 3
        and len({a, b} & mega_forms) <= rules["maximum_megas_per_team"]
        and sum(own_stats[key].level > 50 for key in (a, b)) <= 1
    ]

    opponents = []
    for row in payload["opponents"]:
        team = parse_team(catalog, [kits[key].json() for key in row["team"]])
        specimens = [
            modeled_stats(catalog.species[build.species_id], build, cpms, rules, opponent=True)
            for build in team
        ]
        if sum(stats.level > 50 for stats in specimens) > 1:
            raise ValueError(f"Opponent panel needs multiple Best Buddies: {row['team']}")
        opponents.append(make_side(catalog, team, cpms, ruleset=rules, opponent=True))
    knowledge = {
        key: public_combat_options(catalog, key, cpms, rules) for key in kits
    }
    return (catalog, cpms, rules, anchor, anchor_builds, own, anchors, opponents,
            knowledge, pairs, own_stats, stats)


def initialize(prepared):
    global _state
    catalog, cpms, rules, _, _, own, anchors, opponents, knowledge, *_ = prepared
    _state = (own, anchors, opponents, knowledge, public_rollout_builder(catalog, cpms, rules))
    starting_opponent.cache_clear()


@lru_cache(maxsize=None)
def starting_opponent(index, shields):
    return replace(_state[2][index], shields=shields)


def evaluate(task):
    pair, lead, kit = task
    own, anchors, opponents, knowledge, forecast = _state
    original = anchors[kit], own[pair[0]], own[pair[1]]
    order = (lead, *(index for index in range(3) if index != lead))
    members = tuple(original[index] for index in order)
    anchor_slot = order.index(0)
    policy = replace(POLICIES[OWN_POLICY], replacement="public_rollout", cmp_tie="simultaneous")
    results = []
    for shields in SHIELDS:
        player = SideState(members, shields=shields)
        for i in range(len(opponents)):
            opponent = starting_opponent(i, shields)
            trace = run_battle(
                player, opponent, policy, POLICIES[OPP_POLICY], chance_seed=SEED,
                fresh_battle=True, public_combat=knowledge, public_rollout_member=forecast,
            )
            if trace.reason != "faint":
                raise ValueError(f"Incomplete simulation: {task}, {shields=}, {i=}: {trace.reason}")
            voluntary = first_entry_slot(trace.events, ("a:swap:", "a:post_charge_swap:"))
            entry = first_entry_slot(trace.events, ("a:swap:", "a:post_charge_swap:", "a:forced_swap:"))
            role = (
                "lead" if lead == 0 else
                "closer" if trace.a.active == anchor_slot and len(trace.a.remaining) <= 1 else
                "first_voluntary_switch" if voluntary == anchor_slot and entry == anchor_slot else
                "played" if any(event.startswith((
                    f"a:swap:{anchor_slot}", f"a:forced_swap:{anchor_slot}:",
                    f"a:post_charge_swap:{anchor_slot}:",
                )) for event in trace.events) else "unused"
            )
            results.append([trace.winner, role])
    return results


def first_entry_slot(events, prefixes):
    for event in events:
        for prefix in prefixes:
            if event.startswith(prefix):
                return int(event.removeprefix(prefix).split(":", 1)[0])
    return None


def score(cells, weights):
    by_shield = []
    for offset in range(0, len(cells), len(weights)):
        total = Counter()
        for (winner, _), weight in zip(cells[offset:offset + len(weights)], weights):
            total[winner] += weight
        by_shield.append([total["a"], total["b"], total[None]])
    wins = sum(row[0] for row in by_shield)
    ties = sum(row[2] for row in by_shield)
    return (2 * wins + ties, wins), by_shield


def evaluate_batch(executor, tasks, out, weights, phase):
    rows = []
    with out.open("x", encoding="utf-8", buffering=1) as journal:
        for task, cells in zip(tasks, executor.map(evaluate, tasks, chunksize=3), strict=True):
            key, shield_scores = score(cells, weights)
            row = {"pair": task[0], "lead": task[1], "kit": task[2],
                   "rank_key": key, "shield_scores": shield_scores, "cells": cells}
            journal.write(json.dumps(row, separators=(",", ":")) + "\n")
            rows.append(row)
            if len(rows) % 100 == 0 or len(rows) == len(tasks):
                print(f"{phase}: {len(rows)}/{len(tasks)} configurations", flush=True)
    return rows


def ranking(row):
    return (-row["rank_key"][0], -row["rank_key"][1], row["pair"], row["lead"], row["kit"])


def run(workers, finalists, out_dir):
    source = BATTERY.read_bytes()
    payload = json.loads(source)
    prepared = prepare(payload)
    catalog, _, rules, anchor, builds, _, _, _, _, pairs, own_stats, stats = prepared
    weights = [row["weight"] for row in payload["opponents"]]
    if finalists < 10 or finalists > len(pairs):
        raise ValueError("Finalist count must retain at least ten and fit the candidate pool")
    out_dir.mkdir(parents=True, exist_ok=False)
    print(f"{len(pairs)} legal teams; {len(builds)} anchor kits; {len(weights)} opponents; "
          f"{len(SHIELDS)} shield starts; weight {sum(weights)} per shield start", flush=True)
    with ProcessPoolExecutor(max_workers=workers, initializer=initialize, initargs=(prepared,)) as executor:
        base_tasks = [(pair, lead, 0) for pair in pairs for lead in range(3)]
        base_rows = evaluate_batch(executor, base_tasks, out_dir / "screen.jsonl", weights, "screen")
        finalist_pairs = list(dict.fromkeys(row["pair"] for row in sorted(base_rows, key=ranking)))[:finalists]
        finalist_set = set(finalist_pairs)
        moveset_tasks = [(pair, lead, kit) for pair in finalist_pairs
                         for lead in range(3) for kit in range(1, len(builds))]
        finalist_rows = [row for row in base_rows if row["pair"] in finalist_set]
        finalist_rows.extend(evaluate_batch(executor, moveset_tasks, out_dir / "alternatives.jsonl",
                                            weights, "moveset"))

    report = {
        "battery_sha256": hashlib.sha256(source).hexdigest(),
        "engine_sha256": engine_fingerprint(),
        "catalog": catalog.raw["season_overlay"],
        "ruleset": rules["ruleset_id"], "anchor": stats.__dict__,
        "own_policy": OWN_POLICY, "opponent_policy": OPP_POLICY,
        "chance_seed": SEED, "shields": SHIELDS, "weight_per_shield": sum(weights),
        "partner_stats": {key: value.__dict__ for key, value in own_stats.items()},
        "anchor_kits": [build.json() for build in builds],
        "legal_teams": len(pairs), "known_primary_forms": len({key for pair in pairs for key in pair}),
        "finalist_teams": finalists,
        "battles": (len(base_tasks) + len(moveset_tasks)) * len(weights) * len(SHIELDS),
        "top": [],
    }
    final_order = sorted(finalist_rows, key=ranking)
    for pair in list(dict.fromkeys(row["pair"] for row in final_order))[:10]:
        matching = [row for row in final_order if row["pair"] == pair]
        top = matching[0]
        same_kit = [row for row in matching if row["kit"] == top["kit"]]
        report["top"].append({"team": [anchor, *pair], "best": top, "same_kit_by_lead": same_kit,
                              "best_kit_by_lead": [
                                  next(row for row in matching if row["lead"] == i) for i in range(3)
                              ]})
    (out_dir / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--finalists", type=int, default=16)
    args = parser.parse_args()
    run(args.workers, args.finalists, args.out)


if __name__ == "__main__":
    main()

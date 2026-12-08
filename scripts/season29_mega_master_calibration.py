"""Matched Mega Master comparisons against the frozen and owner stress panels."""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from itertools import product
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.experiment_cache import dependencies, digest
from countercurrent.experiments import (BATTLE_CMP_TIE, _LOADED_ENGINE_SHA256, battle_cell,
                                        parse_team, team_json)
from countercurrent.rulesets import ruleset_preflight
from research_engine.elapsed_clock import ElapsedClockModel
from scripts import owner_mega_master_stress as stress
from scripts import team_order_eval_20261119 as frozen

POLICIES = ("typed_pressure_protect", "revealed_matchup_protect", "public_counterplay")
PAIRED_VARIANTS = ("baseline", "threat")
OPPONENT_SCENARIOS = {
    "baseline": ("protect_cheap", None),
    "typed": ("typed_pressure_protect", None),
    "switch": ("revealed_matchup_protect", None),
    "hold": ("revealed_matchup_preserve", None),
    "threat": ("public_threat_pressure", None),
    "clock": ("revealed_matchup_protect", 8000),
    "bank": ("bank_for_coverage_protect", None),
    "counterplay": ("public_counterplay", None),
    "survival": ("survival_protect", None),
}
# One source-legal slot change per reported threat, for sensitivity only.
# Neither source recommendations nor the aggregate outcomes identify live kits.
THREAT_LOADOUTS = {
    "gyarados_mega": {"fast_move": "DRAGON_TAIL"},
    "xerneas": {"charged_moves": ["THUNDER", "MOONBLAST"]},
    "groudon_primal": {"fast_move": "MUD_SHOT"},
}
THREATS = tuple(THREAT_LOADOUTS)
XERNEAS = dict(species_id="xerneas", fast_move="GEOMANCY",
               charged_moves=["CLOSE_COMBAT", "MOONBLAST"], ivs=[15, 15, 15], level=50)
OWNER = [frozen.PO, XERNEAS, frozen.MM]


def _init(season, teams, opponents):
    global CATALOG, CPMS, RULESET, TEAMS, OPPONENTS
    CATALOG = Catalog.pinned(season=season)
    CPMS = load_reference_cpm()
    RULESET = ruleset_preflight(frozen.RULESET, catalog=CATALOG)
    TEAMS = {key: parse_team(CATALOG, team) for key, team in teams.items()}
    OPPONENTS = {key: parse_team(CATALOG, team) for key, team in opponents.items()}


def _cell(task):
    team, foe, policy, reply, seed, charge_ms = task
    result = battle_cell(CATALOG, TEAMS[team], OPPONENTS[foe], policy, reply,
                         seed, BATTLE_CMP_TIE, stress.CAP, CPMS, ruleset=RULESET,
                         own_replacement="first",
                         elapsed_clock_model=ElapsedClockModel(charge_ms) if charge_ms is not None else None)
    return result["utility"]


def evaluate(*, season=None, seeds=(0,), workers=3, variants=PAIRED_VARIANTS, comparison_teams=3, threat_loadouts=False):
    catalog = Catalog.pinned(season=season)
    deps = dependencies(catalog)
    if deps["engine_sha256"] != _LOADED_ENGINE_SHA256:
        raise ValueError("Engine files changed after import; restart the study")
    draws = frozen.sample600()
    builds, exceptions = frozen.opponent_teams(catalog, draws)
    opponents = {key: team_json(team) for key, team in builds.items()}
    frequencies = Counter(draw["id"] for draw in draws)
    teams = {"owner": OWNER}
    for key, _ in frequencies.most_common(comparison_teams):
        teams[key] = opponents[key]

    panels = {"frozen": {key: Fraction(count, len(draws)) for key, count in frequencies.items()}}
    owner_rows, owner_sha = stress.build_panel(catalog)
    for name in ("stress", "stress_reference", "fire_blast_reference", "fire_blast_alternate"):
        panels[name] = Counter()
    for row in owner_rows:
        cases = row["cases"]
        reference_count = sum(not case["fire_blast"] for case in cases)
        for case in cases:
            key = digest(case["team"])
            opponents[key] = case["team"]
            panels["stress"][key] += Fraction(1, len(owner_rows) * len(cases))
            if not case["fire_blast"]:
                panels["stress_reference"][key] += Fraction(1, len(owner_rows) * reference_count)
            if row["battle_id"] in stress.FIRE_BLAST_ROWS:
                group = "fire_blast_alternate" if case["fire_blast"] else "fire_blast_reference"
                panels[group][key] += Fraction(1, len(stress.FIRE_BLAST_ROWS) * reference_count)

    if threat_loadouts:
        # Each reference and alternate panel shares the very same draw counts.
        for species, change in THREAT_LOADOUTS.items():
            reference = {key: weight for key, weight in panels["frozen"].items()
                         if any(member["species_id"] == species for member in opponents[key])}
            mass = sum(reference.values())
            panels[f"{species}_reference"] = {key: weight / mass for key, weight in reference.items()}
            alternate = Counter()
            for key, weight in reference.items():
                team = [{**member, **change} if member["species_id"] == species else member
                        for member in opponents[key]]
                alt_key = digest(team)
                opponents[alt_key] = team
                alternate[alt_key] += weight / mass
            panels[f"{species}_alternate"] = alternate

    by_variant = {}
    with ProcessPoolExecutor(workers, initializer=_init, initargs=(season, teams, opponents)) as pool:
        for variant in variants:
            reply, charge_ms = OPPONENT_SCENARIOS[variant]
            tasks = list(product(teams, opponents, POLICIES, (reply,), seeds, (charge_ms,)))
            values = dict(zip(tasks, pool.map(_cell, tasks, chunksize=4), strict=True))

            def summarize(team, policy, weights):
                return stress._bounds(
                    ({"utility": values[team, foe, policy, reply, seed, charge_ms]}, weight / len(seeds))
                    for foe, weight in weights.items() for seed in seeds)

            results = {}
            for team in teams:
                results[team] = {}
                for name, weights in panels.items():
                    groups = {"all": weights}
                    for species in THREATS:
                        subset = {foe: weight for foe, weight in weights.items()
                                  if any(member["species_id"] == species for member in opponents[foe])}
                        mass = sum(subset.values())
                        if mass:
                            groups[species] = {foe: weight / mass for foe, weight in subset.items()}
                    results[team][name] = {
                        group: {policy: summarize(team, policy, weights) for policy in POLICIES}
                        for group, weights in groups.items()
                    }
            by_variant[variant] = dict(opponent_policy=reply, extra_ms_per_charge=charge_ms, results=results)
            print(f"Completed {variant}", file=sys.stderr, flush=True)
    if dependencies(catalog) != deps:
        raise ValueError("Engine dependencies changed during the study")
    return dict(season=season, ruleset=frozen.RULESET, seeds=seeds, teams=teams,
                dependencies=deps, owner_source_sha256=owner_sha,
                frozen_draws=len(draws), frozen_scenarios=len(frequencies),
                frozen_threat_draws={species: sum(species in draw["species_ids"] for draw in draws)
                                     for species in THREATS},
                equipment_exceptions=exceptions, variants=by_variant)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--overwrite", action="store_true", help="Replace an existing output file")
    parser.add_argument("--season", choices=("daydream-destinations",))
    parser.add_argument("--seed", type=int, action="append")
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--threat-loadouts", action="store_true",
                        help="Include matched alternative equipment for each reported threat")
    parser.add_argument("--comparison-teams", type=int, default=3,
                        help="Number of most frequently drawn ordered teams to score alongside the owner")
    parser.add_argument("--variant", action="append", choices=OPPONENT_SCENARIOS,
                        help="Opponent scenario (default: baseline and public threat)")
    args = parser.parse_args(argv)
    seeds = args.seed or [0]
    if args.workers < 1 or min(seeds) < 0 or len(set(seeds)) != len(seeds):
        parser.error("Use distinct nonnegative seeds and at least one worker")
    if args.comparison_teams < 0 or (args.variant and len(set(args.variant)) != len(args.variant)):
        parser.error("Use a nonnegative comparison-team count and distinct variants")
    existing_output = f"output already exists: {args.out}. Use --overwrite to replace it."
    if not args.overwrite and (args.out.exists() or args.out.is_symlink()):
        parser.error(existing_output)
    report = evaluate(season=args.season, seeds=seeds, workers=args.workers,
                      variants=args.variant or PAIRED_VARIANTS, comparison_teams=args.comparison_teams,
                      threat_loadouts=args.threat_loadouts)
    payload = json.dumps(report, indent=2, allow_nan=False) + "\n"
    try:
        # Exclusive creation also protects files created while evaluation runs.
        with args.out.open("w" if args.overwrite else "x", encoding="utf-8") as output:
            output.write(payload)
    except FileExistsError:
        parser.error(existing_output)


if __name__ == "__main__":
    main()

"""Replay frozen Daydream team builds with the two-stage search's exact cells."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.experiment_cache import dependencies, digest
from countercurrent.experiments import policy_names
from countercurrent.rulesets import ruleset_preflight
from countercurrent.run_search import _save
from countercurrent.two_stage_team_search import CellStore, cell_key, load_draws, score


def replay(team_path, draw_paths, output, *, opponent_policies, seeds, workers, iv_band):
    policy_names(list(opponent_policies))
    catalog = Catalog.pinned(season="daydream-destinations")
    cpms = load_reference_cpm()
    deps = dict(dependencies(catalog), loaded_cpms_sha256=digest(cpms))
    rules = ruleset_preflight(
        {"format_id": "great", "ruleset_id": "ordinary_great_1500_v1"}, catalog=catalog
    )
    teams = json.loads(team_path.read_text())
    own_policy = "revealed_matchup_protect"
    replacement = "revealed_matchup"
    cap = 900
    output.mkdir(parents=True, exist_ok=True)
    report = {"dependencies": deps, "teams": teams, "own_policy": own_policy,
              "replacement": replacement, "ruleset": rules, "max_turns": cap,
              "opponent_iv_band": iv_band, "batteries": {}}
    draw_paths = tuple(draw_paths)
    stems = {path.stem for path in draw_paths}
    batteries = report["batteries"]
    with CellStore(output / "cells.jsonl") as store:
        for path in draw_paths:
            draw_ids, opponents, provenance = load_draws(path)
            draw_rules = ruleset_preflight(provenance["ruleset"], catalog=catalog)
            if draw_rules["ruleset_id"] != rules["ruleset_id"]:
                raise ValueError(f"{path} has a different battle ruleset")
            results = {}
            # Keep existing stem keys and reserve all input stems before adding suffixes.
            label = path.stem
            if label in batteries:
                suffix = 2
                while f"{label}-{suffix}" in stems or f"{label}-{suffix}" in batteries:
                    suffix += 1
                label = f"{label}-{suffix}"
            batteries[label] = {
                "draw_ids": draw_ids, "provenance": provenance, "results": results
            }
            for policy in opponent_policies:
                policy_results = results[policy] = {}
                for seed in seeds:
                    tasks = []
                    index = {}
                    for name, team in teams.items():
                        for draw_id, opponent in opponents.items():
                            key = cell_key(
                                team, opponent, own_policy, policy, cap, rules, replacement,
                                deps=deps, opponent_iv_band=iv_band, chance_seed=seed,
                            )
                            index[name + "#" + draw_id] = key
                            tasks.append((key, team, opponent, own_policy, policy, cap,
                                          replacement, iv_band, seed))
                    store.fill(tasks, workers, (catalog, cpms, rules))
                    policy_results[str(seed)] = {
                        name: {
                            **score(store.cells, index, name, draw_ids),
                            "per_opponent": {
                                draw_id: store.cells[index[name + "#" + draw_id]]
                                for draw_id in opponents
                            },
                        }
                        for name in teams
                    }
    _save(output, "report.json", json.dumps(report, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--teams", required=True, type=Path)
    parser.add_argument("--draws", required=True, action="append", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--opponent-policy", action="append")
    parser.add_argument("--seed", action="append", type=int)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--iv-band", action="store_true")
    args = parser.parse_args()
    if args.out.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        parser.error("--out must be outside the repository")
    if args.seed and (min(args.seed) < 0 or len(set(args.seed)) != len(args.seed)):
        parser.error("--seed values must be distinct nonnegative integers")
    if args.workers < 1:
        parser.error("--workers must be positive")
    replay(
        args.teams, args.draws, args.out,
        opponent_policies=args.opponent_policy or ["revealed_matchup_protect"],
        seeds=args.seed or [0], workers=args.workers, iv_band=args.iv_band,
    )


if __name__ == "__main__":
    main()

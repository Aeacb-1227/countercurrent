"""Replay the November 20/22 owner trios as a separate Mega Master stress panel."""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from functools import partial
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from countercurrent.behavior_range import (BEHAVIOR_RANGE_BASIS, OPPONENT_BEHAVIOR_POLICIES,
                                           opponent_behavior_range)
from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.experiment_cache import dependencies, digest
from countercurrent.experiments import _LOADED_ENGINE_SHA256, make_side, parse_team, policy_names, team_json
from countercurrent.meta_opponent_log import parse_csv
from countercurrent.rulesets import require_released, ruleset_preflight
from countercurrent.two_stage_team_search import _battle, _init
from research_engine.elapsed_clock import ElapsedClockModel
from scripts import team_order_eval_20261119 as frozen

SOURCE = ROOT / "data/meta/2026-12-01-owner-mega-master-opponents.csv"
STRESS_SHARE = Fraction(1, 20)
CAP = 900
FIRE_BLAST_ROWS = {"owner-2026-11-20-ml-03", "owner-2026-11-20-ml-04"}
EXCLUDED = {
    "owner-2026-11-22-ml-09": "two Mega/Primal forms in the reported trio",
    "owner-2026-11-22-ml-15": "third slot unreported",
}

# A single value identifies the written form. Multiple values are explicit
# equal-weight hypotheses within this observation, never population estimates.
ALIASES = {
    "Primal Kyogre": ("kyogre_primal",),
    "Mega Gardevoir": ("gardevoir_mega",),
    "Ho-Oh": ("ho_oh",),
    "Mewtwo Y": ("mewtwo_mega_y",),
    "Mewtwo X": ("mewtwo_mega_x",),
    "Palkia": ("palkia", "palkia_origin"),
    "Mega Gyarados": ("gyarados_mega",),
    "Mega Garchomp": ("garchomp_mega",),
    "Dusk Mane": ("necrozma_dusk_mane",),
    "Zacian": ("zacian_hero", "zacian_crowned_sword"),
    "Kyurem White": ("kyurem_white",),
    "Kyurem Black": ("kyurem_black",),
    "Primal Groudon": ("groudon_primal",),
    "Keldeo": ("keldeo_ordinary",),  # Sacred Sword was reported.
    "Zamazenta": ("zamazenta_hero", "zamazenta_crowned_shield"),
    "Mega Rayquaza": ("rayquaza_mega",),
}


def _build_opponent(catalog, rankings, forms, *, fire_blast):
    buddy = "palkia_origin" if "palkia_origin" in forms else forms[0]
    team = []
    for form in forms:
        pokemon = catalog.species[form]
        fast, *charges = rankings[form]
        charges = [move for move in charges if move not in pokemon.get("extraChargedMoves", ())]
        if form in ALIASES["Palkia"]:
            coverage = "SPACIAL_REND" if form == "palkia_origin" else "DRACO_METEOR"
            charges = ["AQUA_TAIL", "FIRE_BLAST" if fire_blast else coverage]
        build = dict(species_id=form, fast_move=fast, charged_moves=charges,
                     ivs=[15, 15, 15], level=51.0 if buddy == form else 50.0)
        if "supermega" in pokemon.get("tags", ()):
            build["mega_level"] = 4
        team.append(build)
    return team_json(parse_team(catalog, team))


def build_panel(catalog, *, source_bytes=None):
    """Keep the written slots, ignore outcomes, and retain mass per observed row."""
    raw = SOURCE.read_bytes() if source_bytes is None else source_bytes
    rankings_bytes = frozen._checked(frozen.RANKINGS, frozen.RANKINGS_SHA256)
    rankings = {row["speciesId"]: row["moveset"] for row in json.loads(rankings_bytes)}
    observations = parse_csv(raw.decode())
    included = []
    for row in observations:
        if (row.league, row.format_id, row.source_kind) != ("master", "master-mega", "self_report"):
            raise ValueError(f"Unexpected owner panel scope for {row.battle_id}")
        if row.battle_id in EXCLUDED:
            continue
        hypotheses = [ALIASES.get(name, (name.casefold(),)) for name in row.opponent_team]
        cases = []
        for forms, fire_blast in product(product(*hypotheses),
                                        (False, True) if row.battle_id in FIRE_BLAST_ROWS else (False,)):
            require_released(catalog, forms, "source_released", context=row.battle_id)
            cases.append({"fire_blast": fire_blast,
                          "team": _build_opponent(catalog, rankings, forms, fire_blast=fire_blast)})
        included.append({"battle_id": row.battle_id, "written_order": list(row.opponent_team), "cases": cases})
    if not included:
        raise ValueError("The owner stress panel has no usable observations")
    return included, sha256(raw).hexdigest()


def _bounds(cells):
    """Each supplied weight is an exact part of a normalized panel."""
    mass = {key: Fraction(0) for key in ("W", "L", "T", "unresolved")}
    for cell, weight in cells:
        outcome = "unresolved" if cell["utility"] is None else {1: "W", .5: "T", 0: "L"}[cell["utility"]]
        mass[outcome] += weight
    low = mass["W"] + mass["T"] / 2
    return {**{key: float(value) for key, value in mass.items()},
            "score_bounds": [float(low), float(low + mass["unresolved"])]}


def evaluate(*, own_policy="public_counterplay", opponent_policy="protect_cheap",
             seeds=(0,), workers=1, with_frozen_baseline=False, team=None, season=None, extra_ms_per_charge=None):
    policy_names([own_policy], own=True)
    policy_names([opponent_policy])
    if (not seeds or len(set(seeds)) != len(seeds)
            or any(type(seed) is not int or seed < 0 for seed in seeds)
            or type(workers) is not int or workers < 1):
        raise ValueError("Use distinct nonnegative seeds and at least one worker")
    catalog = Catalog.pinned(season=season)
    cpms = load_reference_cpm()
    deps = dependencies(catalog)
    if deps["engine_sha256"] != _LOADED_ENGINE_SHA256:
        raise ValueError("Engine files changed after import; restart Python before running the stress panel")
    ruleset = ruleset_preflight(frozen.RULESET, catalog=catalog)
    owner = frozen.ORDERS["1_WK_MM_PO"] if team is None else team
    if team is not None:
        builds = parse_team(catalog, team)
        require_released(catalog, {build.species_id for build in builds}, ruleset["eligibility_mode"],
                         context="Submitted team")
        make_side(catalog, builds, cpms, ruleset=ruleset)
    panel, source_sha = build_panel(catalog)
    for row in panel:
        for case in row["cases"]:
            case["id"] = digest(case["team"])
    main_counts = {}
    baseline_teams = {}
    if with_frozen_baseline:
        main_draws = frozen.sample600()
        main_counts = Counter(draw["id"] for draw in main_draws)
        teams, exceptions = frozen.opponent_teams(catalog, main_draws)
        baseline_teams = {key: team_json(team) for key, team in teams.items()}
    all_teams = {case["id"]: case["team"] for row in panel for case in row["cases"]}
    all_teams.update(baseline_teams)
    tasks = [((key, seed), owner, team, own_policy, opponent_policy, CAP, "first", False, seed)
             for key, team in all_teams.items() for seed in seeds]
    state = catalog, cpms, ruleset
    clock = ElapsedClockModel(extra_ms_per_charge) if extra_ms_per_charge is not None else None
    run_cell = partial(_battle, elapsed_clock_model=clock)
    if workers == 1:
        results = dict(map(partial(run_cell, state=state), tasks))
    else:
        with ProcessPoolExecutor(workers, initializer=_init, initargs=(state,)) as pool:
            results = dict(pool.map(run_cell, tasks, chunksize=1))

    stress_cells = []
    for row in panel:
        row_cells = []
        for case in row["cases"]:
            case["results"] = {str(seed): results[case["id"], seed] for seed in seeds}
            row_cells.extend((result, Fraction(1, len(seeds) * len(row["cases"])))
                             for result in case["results"].values())
        row["score"] = _bounds(row_cells)
        stress_cells.extend((result, weight / len(panel)) for result, weight in row_cells)

    report = {
        "status": "supplemental_stress_only", "default_rank_used": False,
        "dependencies": deps, "ruleset": ruleset["ruleset_id"],
        "source_sha256": source_sha, "rankings_sha256": frozen.RANKINGS_SHA256,
        "stress_share": float(STRESS_SHARE),
        "owner_build": owner, "own_policy": own_policy, "opponent_policy": opponent_policy,
        "owner_replacement": "first", "seeds": list(seeds), "turn_cap": CAP,
        "rows": panel, "excluded": EXCLUDED, "stress": _bounds(stress_cells),
    }
    if season is not None:
        report["season"] = season
    if clock is not None:
        report["elapsed_clock_model"] = {"extra_ms_per_charge": extra_ms_per_charge,
                                         "evidence_basis": clock.evidence_basis}
    if with_frozen_baseline:
        count = sum(main_counts.values()) * len(seeds)
        main_cells = [(results[key, seed], Fraction(multiplicity, count))
                      for key, multiplicity in main_counts.items() for seed in seeds]
        report["baseline"] = _bounds(main_cells)
        report["blend"] = _bounds(
            [(cell, weight * (1 - STRESS_SHARE)) for cell, weight in main_cells]
            + [(cell, weight * STRESS_SHARE) for cell, weight in stress_cells])
        report["baseline_equipment_exceptions"] = exceptions
    if dependencies(catalog) != deps:
        raise ValueError("Engine dependencies changed during the stress evaluation")
    return report


def evaluate_behavior_range(**options):
    default = evaluate(**options)
    default_policy = default["opponent_policy"]
    policies = {default_policy: default}
    for name in OPPONENT_BEHAVIOR_POLICIES:
        if name != default_policy:
            replay = evaluate(**{**options, "opponent_policy": name})
            if any(replay[key] != default[key] for key in ("dependencies", "source_sha256", "rankings_sha256")):
                raise ValueError("Opponent behavior inputs changed between matched replays")
            policies[name] = replay
    evidence = {}
    for section in ("stress", "baseline", "blend"):
        if section in default:
            outcomes = {name: report[section] for name, report in policies.items()}
            evidence[section] = {
                "by_policy": outcomes,
                "range": opponent_behavior_range({name: row["score_bounds"] for name, row in outcomes.items()}),
            }
    default["opponent_behavior"] = {"basis": BEHAVIOR_RANGE_BASIS, **evidence}
    return default


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--seed", action="append", type=int, default=[])
    parser.add_argument("--own-policy", default="public_counterplay")
    parser.add_argument("--opponent-policy", default="protect_cheap")
    parser.add_argument("--with-frozen-baseline", action="store_true")
    parser.add_argument("--behavior-range", action="store_true")
    parser.add_argument("--season", choices=("daydream-destinations",))
    parser.add_argument("--extra-ms-per-charge", type=int,
                        help="Hypothetical extra switch-clock time per resolved Charged Attack")
    parser.add_argument("--team", type=Path, help="Exact ordered team JSON array (default David's November 22 team)")
    args = parser.parse_args(argv)
    team = json.loads(args.team.read_text(encoding="utf-8")) if args.team else None
    if args.team and type(team) is not list:
        parser.error("--team requires an ordered JSON array")
    run = evaluate_behavior_range if args.behavior_range else evaluate
    report = run(own_policy=args.own_policy, opponent_policy=args.opponent_policy,
                 seeds=tuple(args.seed) or (0,), workers=args.workers,
                 with_frozen_baseline=args.with_frozen_baseline, team=team, season=args.season,
                 extra_ms_per_charge=args.extra_ms_per_charge)
    args.out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("stress", "baseline", "blend", "opponent_behavior")
                      if key in report}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Compare ordinary Great League loadouts on a frozen November opponent panel."""
from __future__ import annotations

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
import json
from pathlib import Path
from statistics import mean
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from countercurrent.catalog import Catalog, battle_stats, load_reference_cpm
from countercurrent.cup_config import load_cup
from countercurrent.exhaustive_search import _chance_panel, build_pool
from countercurrent.experiment_cache import dependencies
from countercurrent.form_duel import _side, form_member
from countercurrent.season_overlay import DAYDREAM_DESTINATIONS
from countercurrent.shield_duel import TURN_CAP, DuelResult, battle_rating, duel, make_fighter
from research_engine.battle_state_core import Move
from research_engine.ordinary_team_battle import DEFAULT_OPPONENT, run_battle

PANEL = ROOT / "data/reference/daydream_open_great_panel.json"
CUP = ROOT / "data/cups/open-great-league.json"
SHIELDS = ((0, 0), (1, 1), (2, 2))
CHANCE_SEEDS = _chance_panel(4, 0)
SHORTLIST_SIZE = 2
_WORKER = None


def initialize(panel, screening):
    global _WORKER
    _WORKER = panel, screening


def fight(fighter, opponent, shields, chance_seed):
    if fighter.form_member is not None or opponent.form_member is not None:
        record = run_battle(_side(fighter, shields[0]), _side(opponent, shields[1]),
                            DEFAULT_OPPONENT, DEFAULT_OPPONENT,
                            chance_seed=chance_seed, max_turns=TURN_CAP)
        hp_a, hp_b = record.a.current.combatant.hp, record.b.current.combatant.hp
        rating = battle_rating(hp_a, fighter.hp, hp_b, opponent.hp, record.winner)
        return DuelResult(record.winner, rating, record.turns, hp_a, hp_b, record.reason, False)
    return duel(fighter, opponent, *shields, plan_for=None, chance_seed=chance_seed)


def evaluate_pair(payload):
    kit, fighter = payload
    panel, screening = _WORKER
    if screening:
        ratings = [
            fight(fighter, opp, shields, 0).rating
            for _, opp in panel for shields in SHIELDS[:2]
        ]
        return kit, {"score": mean(ratings)}
    lines = []
    for opponent_id, opponent in panel:
        stochastic = any(
            0 < move.chance < 1 and (move.self_attack or move.self_defense or move.opp_attack or move.opp_defense)
            for move in (*fighter.charges, *opponent.charges)
        )
        seeds = CHANCE_SEEDS if stochastic else (None,)
        for shields in SHIELDS:
            results = [fight(fighter, opponent, shields, seed) for seed in seeds]
            lines.append({
                "opponent": opponent_id, "shields": list(shields),
                "rating": mean(result.rating for result in results),
                "wins": sum(result.winner == "a" for result in results),
                "losses": sum(result.winner == "b" for result in results),
                "ties": sum(result.winner is None and result.reason == "faint" for result in results),
                "samples": len(results),
            })
    return kit, {"score": mean(line["rating"] for line in lines), "matchups": lines}


def run_batch(choices, panel, workers, *, screening=False):
    with ProcessPoolExecutor(workers, initializer=initialize, initargs=(panel, screening)) as pool:
        return dict(pool.map(evaluate_pair, choices.items(), chunksize=2))


def kit_key(item):
    return item.species_id, item.fast, item.charged


def exact_fighter(catalog, reference, kit, cpms, cp_cap):
    """Build a frozen kit even if local dominance pruning excluded it."""
    sid, fast_id, charges = kit
    source = catalog.species[sid]
    if fast_id not in source["fastMoves"] or not set(charges) <= set(source["chargedMoves"]):
        return None
    stats = battle_stats(source, reference.ivs, reference.level, cpms)
    fast, *moves = [Move.from_gm(catalog.moves[move]) for move in (fast_id, *charges)]
    if any(move.damage_method or move.is_mega_move for move in (fast, *moves)):
        return None
    fighter = make_fighter(sid, source["types"], stats.attack, stats.defense, stats.hp,
                           reference.shadow, fast, tuple(moves))
    if reference.fighter.form_member is not None:
        fighter = replace(fighter, form_member=form_member(catalog, sid, stats, cpms,
                                                          cp_cap, fast, tuple(moves)))
    return fighter


def rank_rows(results, *, limit=None):
    by_form = defaultdict(list)
    for kit, row in results.items():
        by_form[kit[0]].append((kit, row))
    return {sid: sorted(kits, key=lambda entry: (-entry[1]["score"], entry[0]))[:limit]
            for sid, kits in by_form.items()}


def public_kit(kit):
    return {"fast": kit[1], "charged": list(kit[2])}


def run(workers):
    frozen = json.loads(PANEL.read_text(encoding="utf-8"))
    old, new = Catalog.pinned(), Catalog.pinned(season=DAYDREAM_DESTINATIONS)
    requested = {r["species_id"] for r in frozen["rows"]}
    requested.update(sid for sid, p in old.species.items()
                     if p["released"] and "mega" not in p.get("tags", ())
                     and any(p[slot] != new.species[sid][slot] for slot in ("fastMoves", "chargedMoves")))
    cpms = load_reference_cpm()
    cup = load_cup(CUP)
    scoped_cup = replace(cup, rules=(*cup.rules, {"op": "allow_species_ids", "ids": sorted(requested)}))
    panel_input = [r for r in frozen["rows"] if r["source_rank"] <= 24]

    versions = {}
    shortlisted = set()
    for label, catalog in (("preseason", old), ("daydream", new)):
        loadouts, _, _ = build_pool(catalog, scoped_cup, cpms)
        references = {}
        choices = {}
        for item in loadouts:
            references.setdefault(item.species_id, item)
            if len(item.charged) == 2:
                choices[kit_key(item)] = item.fighter
        panel = []
        for row in panel_input:
            sid = row["species_id"]
            fast, *charges = row["moves"]
            kit = (sid, fast, tuple(sorted(charges)))
            fighter = exact_fighter(catalog, references[sid], kit, cpms, cup.cp_cap)
            if fighter is None:
                raise ValueError(f"Frozen panel kit was unavailable in {label}: {kit}")
            panel.append((sid, fighter))
        print(f"{label}: screening {len(choices)} kits", file=sys.stderr, flush=True)
        screen_panel = tuple((sid, fighter) for sid, fighter in panel if fighter.form_member is None)
        screen = run_batch(choices, screen_panel, workers, screening=True)
        shortlist = rank_rows(screen, limit=SHORTLIST_SIZE)
        shortlisted.update(kit for rows in shortlist.values() for kit, _ in rows)
        versions[label] = catalog, references, panel, len(choices)

    report = {
        "scope": "Fixed-panel ordinary Great League ranking of screened exact two-charge kits",
        "cup": cup.cup_id, "panel": panel_input, "screen_shields": [list(s) for s in SHIELDS[:2]],
        "shield_scenarios": [list(s) for s in SHIELDS], "chance_seeds": list(CHANCE_SEEDS),
        "screen_shortlist_per_form_and_version": SHORTLIST_SIZE,
        "requested_forms": sorted(requested), "versions": {},
    }
    for label, (catalog, references, panel, screened) in versions.items():
        choices = {}
        for kit in sorted(shortlisted):
            fighter = exact_fighter(catalog, references[kit[0]], kit, cpms, cup.cp_cap)
            if fighter is not None:
                choices[kit] = fighter
        print(f"{label}: scoring {len(choices)} kits × {len(panel)} opponents × {len(SHIELDS)} shields",
              file=sys.stderr, flush=True)
        results = run_batch(choices, panel, workers)
        best = rank_rows(results)
        order = sorted(best, key=lambda sid: (-best[sid][0][1]["score"], sid))
        ranked = [
            {"rank": rank, "species_id": sid, "kit": public_kit(best[sid][0][0]), **best[sid][0][1]}
            for rank, sid in enumerate(order, 1)
        ]
        report["versions"][label] = {
            "dependencies": dependencies(catalog),
            "season_overlay": catalog.raw.get("season_overlay"),
            "screened_kits": screened, "scored_kits": len(choices),
            "omitted_forms": sorted(requested - set(best)),
            "ranked": ranked,
            "scored_kits_by_form": {
                sid: [{"kit": public_kit(kit), "score": row["score"]} for kit, row in rows]
                for sid, rows in best.items()
            },
        }
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("--workers must be positive")
    if args.out.exists():
        parser.error("--out must name a new file")
    report = run(args.workers)
    with args.out.open("x", encoding="utf-8") as output:
        json.dump(report, output, indent=2, allow_nan=False)
        output.write("\n")


if __name__ == "__main__":
    main()

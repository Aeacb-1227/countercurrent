"""Search every cup-legal Pokémon and moveset, then build teams from the strong ones.

After the strong-pool search, a hole-filler pass scans species and movesets
the standalone cutoff dropped. A pair's losses across the shield scenarios
pick the third. Alternate fast moves stay eligible when they answer those
losses. The team score is still the independent-duel model, not a ladder rate.

The species, moves, stats, and cup bans come from the pinned Game Master plus
the cup JSON. Popularity never removes a moveset. A moveset is removed only
when another moveset on the same Pokémon strictly dominates it.

The 1v1 score is a shield duel. The team score adds coverage and an ordered
lead/switch/closer proxy. Those team weights are a model.
The report says so. It is not a ladder win rate.

Runs can stop and continue. Finished 1v1 scores stay in a SQLite file in the
output directory. A changed cup or a changed moveset list will not reuse an
old file; pick a new output directory instead. Changed Game Master move or
stat numbers also count as a changed moveset list, even when no id changes.
"""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, replace
from hashlib import sha256
from itertools import combinations, permutations
import json
import os
from pathlib import Path
from random import Random
import sqlite3
import sys

from .catalog import Catalog, battle_stats, load_reference_cpm
from .cup_config import CupSpec, eligible_species, load_cup, resolve_published_name, species_name_index
from .experiment_cache import digest, engine_fingerprint
from .form_duel import form_duel, form_member
from .iv_analysis import iv_options
from .legality import modeled_acquisition_minima
from .meta_opponent_log import FIELDS, parse_csv
from .moveset_dominance import prune_movesets, static_panel_score
from .rulesets import is_mega_form
from .team_discovery import (
    plan_completions, reserve_results, select_role_kits, structure_name,
)
from .season_overlay import SEASONS
from .shield_duel import Fighter, duel, make_fighter
from .special_adapters import SUPPORTED_ENTRY_FORMS
from .trait_index import SPECIAL_STATE_FORMS

from research_engine.battle_state_core import Move, SpecialMechanicRequired, type_effectiveness
from research_engine.type_chart import TYPES

CACHE_VERSION = "exhaustive-duel-3"
_GM = Path(__file__).resolve().parent.parent / "data" / "pvpoke" / "gamemaster.json"
_META = Path(__file__).resolve().parent.parent / "data" / "meta"
_WORKER: dict = {}
DEFAULT_CHANCE_SAMPLES = 32
CHANCE_EFFECT_MODEL = (
    "Matchups with chance-based stage effects use seeded trajectories with integer proc stages. "
    "Ordinary plans use expected stages; form-aware plans use the native engine's separate forecast stream. "
    "Both plan before seeing the actual roll. Scores average the sampled "
    "trajectories within each matchup. Finite-sample ranks can change with a different seed or sample count."
)
PANEL_MODEL = (
    "Up to two non-dominated movesets per species. Start with the highest static damage/energy "
    "score, then favor new charged types, a different Fast Attack, and new Charged Attacks, "
    "in that order. Equivalent purified kits share their normal kit's place. Species have equal weight, "
    "split evenly among their sets. No usage data is used."
)


@dataclass(frozen=True)
class Loadout:
    loadout_id: str
    species_id: str
    dex: int
    name: str
    fast: str
    charged: tuple
    elite: tuple
    legacy: tuple
    shadow: bool
    purified: bool
    level: float
    ivs: tuple
    cp: int
    turns_to_first_charge: int
    fighter: Fighter
    mega: bool = False

    def public(self) -> dict:
        return {
            "species_id": self.species_id,
            "name": self.name,
            "dex": self.dex,
            "fast_move": self.fast,
            "charged_moves": list(self.charged),
            "elite_moves": list(self.elite),
            "legacy_moves": list(self.legacy),
            "shadow": self.shadow,
            "purified": self.purified,
            "level": self.level,
            "ivs": list(self.ivs),
            "cp": self.cp,
            "turns_to_first_charge": self.turns_to_first_charge,
        }


def _chance_panel(samples: int, seed: int) -> tuple[int, ...]:
    if type(samples) is not int or not 1 <= samples <= 512:
        raise ValueError("chance_samples must be an integer from 1 to 512")
    if type(seed) is not int or seed < 0:
        raise ValueError("chance_seed must be a nonnegative integer")
    source = Random(seed)
    buckets = {}
    while len(buckets) < samples:
        trajectory_seed = source.getrandbits(64)
        bucket = int(Random(trajectory_seed).random() * samples)
        buckets.setdefault(bucket, trajectory_seed)
    return tuple(buckets[k] for k in range(samples))


CHANCE_SEEDS = _chance_panel(DEFAULT_CHANCE_SAMPLES, 0)


def _init_worker(panel, scenarios, chance_seeds):
    _WORKER["panel"] = panel
    _WORKER["scenarios"] = scenarios
    _WORKER["chance_seeds"] = chance_seeds


@dataclass(frozen=True, slots=True)
class _Matchup:
    rating: float
    turns: float
    min_rating: float
    max_rating: float
    wins: int
    losses: int
    ties: int
    samples: int
    nonwin_turns: int


def _duel_matchup(fighter, opponent, scenario, chance_seeds=CHANCE_SEEDS):
    runner = form_duel if fighter.form_member is not None or opponent.form_member is not None else duel
    stochastic = any(
        0 < move.chance < 1 and (move.self_attack or move.self_defense or move.opp_attack or move.opp_defense)
        for move in (*fighter.charges, *opponent.charges)
    )
    if stochastic:
        results = [runner(fighter, opponent, *scenario, chance_seed=seed) for seed in chance_seeds]
    else:
        results = [runner(fighter, opponent, *scenario)]
    ratings = [result.rating for result in results]
    wins = sum(result.winner == "a" for result in results)
    losses = sum(result.winner == "b" for result in results)
    ties = sum(result.winner is None and result.reason == "faint" for result in results)
    return _Matchup(
        sum(ratings) / len(results), sum(result.turns for result in results) / len(results),
        min(ratings), max(ratings), wins, losses, ties, len(results),
        sum(result.turns for result in results if result.winner != "a"),
    )


def _score_loadout(payload):
    loadout_id, fighter, retain = payload
    details = []
    panel = _WORKER["panel"]
    scenarios = _WORKER["scenarios"]
    totals = {scenario: 0.0 for scenario in scenarios}
    wins = {scenario: 0 for scenario in scenarios}
    losses = {scenario: 0 for scenario in scenarios}
    loss_turns = {scenario: 0 for scenario in scenarios}
    samples = {scenario: 0 for scenario in scenarios}
    total_weight = 0.0
    for opponent, weight in panel:
        total_weight += weight
        for scenario in scenarios:
            result = _duel_matchup(fighter, opponent, scenario, _WORKER["chance_seeds"])
            if retain:
                details.append(result)
            totals[scenario] += weight * result.rating
            wins[scenario] += result.wins
            samples[scenario] += result.samples
            losses[scenario] += result.samples - result.wins
            loss_turns[scenario] += result.nonwin_turns
    rows = []
    for scenario in scenarios:
        rows.append((
            loadout_id,
            f"{scenario[0]}-{scenario[1]}",
            totals[scenario] / (total_weight or 1),
            wins[scenario],
            samples[scenario],
            (loss_turns[scenario] / losses[scenario]) if losses[scenario] else None,
        ))
    return rows, details


def _save_panel(db, loadout_id, details):
    # The cache identity fixes panel and scenario order, fighters and seeds.
    payload = json.dumps([asdict(result) for result in details], separators=(",", ":"))
    db.execute("INSERT OR REPLACE INTO team_panels VALUES (?, ?)", (loadout_id, payload))


def _open_cache(path: Path, identity: str) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT)")
    db.execute(
        """CREATE TABLE IF NOT EXISTS scores (
            loadout_id TEXT, scenario TEXT, mean_rating REAL, wins INTEGER,
            n INTEGER, mean_loss_turns REAL,
            PRIMARY KEY (loadout_id, scenario))"""
    )
    row = db.execute("SELECT v FROM meta WHERE k = 'identity'").fetchone()
    if row and row[0] != identity:
        db.close()
        raise ValueError(
            "This output directory was built for a different cup, moveset list, or Game Master. "
            "Leave it in place and choose a new --output-dir."
        )
    if row is None:
        db.execute("INSERT INTO meta (k, v) VALUES ('identity', ?)", (identity,))
        db.execute("INSERT INTO meta (k, v) VALUES ('version', ?)", (CACHE_VERSION,))
        db.commit()
    db.execute("CREATE TABLE IF NOT EXISTS team_panels (loadout_id TEXT PRIMARY KEY, results TEXT)")
    return db


def _done_ids(db: sqlite3.Connection, scenario_count: int) -> set[str]:
    rows = db.execute(
        "SELECT loadout_id FROM scores GROUP BY loadout_id HAVING COUNT(*) = ?",
        (scenario_count,),
    ).fetchall()
    return {row[0] for row in rows}


def build_pool(catalog, cup: CupSpec, cpms):
    species, exclusion_counts = eligible_species(catalog, cup)
    loadouts = []
    special = []
    dropped = 0
    cannot_fit = 0
    for pokemon in species:
        sid = pokemon["speciesId"]
        dynamic = sid in SUPPORTED_ENTRY_FORMS
        if not dynamic and (pokemon.get("formChange") or pokemon.get("nativeStatBuffs")
                            or sid in SPECIAL_STATE_FORMS - {"smeargle"}):
            special.append({
                "species_id": sid,
                "reason": "unsupported_starting_form",
            })
            continue
        floor_level, min_ivs = modeled_acquisition_minima(pokemon, cup.eligibility)
        try:
            floor_stats = battle_stats(pokemon, min_ivs, floor_level, cpms)
        except ValueError:
            cannot_fit += 1
            continue
        # If the minimum level and IVs exceed the cap, no spread can fit.
        if floor_stats.cp > cup.cp_cap:
            cannot_fit += 1
            continue
        sets = catalog.move_sets(sid, include_one_charge_variants=True)
        kept, removed = (sets, 0) if dynamic else prune_movesets(sets, catalog.moves)
        dropped += removed
        try:
            summary = iv_options(
                pokemon, cpms, cp_cap=cup.cp_cap, max_level=cup.max_level, top_n=1,
                min_level=floor_level, min_ivs=min_ivs,
            )
        except ValueError:
            cannot_fit += 1
            continue
        stats = summary.top_stat_product
        if stats is None:
            cannot_fit += 1
            continue
        tags = set(pokemon.get("tags") or ())
        for moveset in kept:
            fast = Move.from_gm(catalog.moves[moveset.fast_move])
            charged_moves = tuple(Move.from_gm(catalog.moves[move]) for move in moveset.charged_moves)
            if any(move.damage_method or move.is_mega_move for move in (fast, *charged_moves)):
                special.append({
                    "species_id": sid,
                    "fast_move": moveset.fast_move,
                    "charged_moves": list(moveset.charged_moves),
                    "reason": "special_damage_method_not_scored",
                })
                continue
            fighter = make_fighter(
                sid, tuple(pokemon["types"]), stats.attack, stats.defense, stats.hp,
                "shadow" in tags, fast, charged_moves,
            )
            if dynamic:
                try:
                    member = form_member(catalog, sid, stats, cpms, cup.cp_cap, fast, charged_moves)
                except SpecialMechanicRequired as exc:
                    special.append({"species_id": sid, "fast_move": moveset.fast_move,
                                    "charged_moves": list(moveset.charged_moves),
                                    "reason": "unsupported_form_source_contract", "detail": str(exc)})
                    continue
                fighter = replace(fighter, form_member=member)
            charged_key = ",".join(moveset.charged_moves)
            loadouts.append(Loadout(
                loadout_id=f"{sid}|{moveset.fast_move}|{charged_key}",
                species_id=sid,
                dex=int(pokemon["dex"]),
                name=pokemon.get("speciesName") or sid,
                fast=moveset.fast_move,
                charged=tuple(moveset.charged_moves),
                elite=tuple(moveset.elite_moves),
                legacy=tuple(moveset.legacy_moves),
                shadow="shadow" in tags,
                purified="purified" in tags,
                level=stats.level,
                ivs=tuple(stats.ivs),
                cp=stats.cp,
                turns_to_first_charge=fighter.turns_to_first_charge,
                fighter=fighter,
                mega=is_mega_form(pokemon),
            ))
    exclusion_counts = dict(exclusion_counts)
    exclusion_counts["cannot_fit_under_cp"] = cannot_fit
    exclusion_counts["dominated_movesets_removed"] = dropped
    exclusion_counts["special_unscored"] = len(special)
    exclusion_counts["form_aware_loadouts"] = sum(item.fighter.form_member is not None for item in loadouts)
    return tuple(loadouts), tuple(special), exclusion_counts


def choose_panel(catalog, loadouts: tuple[Loadout, ...]) -> tuple[Loadout, ...]:
    """Choose a static anchor and a coverage or timing alternative per species."""
    by_species = {}
    for loadout in _collapse_purified_twins(loadouts):
        pokemon = catalog.species[loadout.species_id]
        fast = catalog.moves[loadout.fast]
        charged = [catalog.moves[move] for move in loadout.charged]
        score = static_panel_score(fast, charged, pokemon["types"])
        by_species.setdefault(loadout.species_id, []).append((score, loadout))

    def static_key(pair):
        score, item = pair
        return score, item.fast, item.charged

    panel = []
    for options in by_species.values():
        _, anchor = max(options, key=static_key)
        panel.append(anchor)
        if len(options) == 1:
            continue
        anchor_charges = set(anchor.charged)
        anchor_types = {catalog.moves[move]["type"] for move in anchor_charges}

        def diversity_key(pair):
            _, item = pair
            types = {catalog.moves[move]["type"] for move in item.charged}
            return (len(types - anchor_types), item.fast != anchor.fast,
                    len(set(item.charged) - anchor_charges), *static_key(pair))

        _, alternative = max((pair for pair in options if pair[1] != anchor), key=diversity_key)
        panel.append(alternative)
    return tuple(panel)


def _panel_weights(panel):
    copies = Counter(item.species_id for item in panel)
    return tuple((item, 1 / copies[item.species_id]) for item in panel)


def score_pool(loadouts, panel, scenarios, db, workers: int, progress: bool = False, *,
               chance_seeds=CHANCE_SEEDS, retain_panels=False) -> int:
    scenario_count = len(scenarios)
    done = _done_ids(db, scenario_count)
    pending = [(item.loadout_id, item.fighter, retain_panels) for item in loadouts if item.loadout_id not in done]
    if not pending:
        return 0
    fighters = [(item.fighter, weight) for item, weight in _panel_weights(panel)]

    def checkpoint(results):
        for index, (rows, details) in enumerate(results, start=1):
            # A full opponent panel can take minutes per loadout. Commit its
            # shield scenarios together as soon as the result is available.
            with db:
                db.executemany("INSERT OR REPLACE INTO scores VALUES (?, ?, ?, ?, ?, ?)", rows)
                if details:
                    _save_panel(db, rows[0][0], details)
            if progress and (index == 1 or index % 25 == 0 or index == len(pending)):
                print(f"scored {index} of {len(pending)} new movesets", file=sys.stderr)

    if workers <= 1:
        _init_worker(fighters, scenarios, chance_seeds)
        checkpoint(map(_score_loadout, pending))
    else:
        with ProcessPoolExecutor(
            max_workers=workers, initializer=_init_worker, initargs=(fighters, scenarios, chance_seeds),
        ) as pool:
            checkpoint(pool.map(_score_loadout, pending))
    return len(pending)


def _means(db: sqlite3.Connection) -> dict[str, float]:
    totals: dict[str, list[float]] = {}
    for loadout_id, mean_rating in db.execute("SELECT loadout_id, mean_rating FROM scores"):
        totals.setdefault(loadout_id, []).append(mean_rating)
    return {key: sum(values) / len(values) for key, values in totals.items() if values}


def _shared_weaknesses(members: tuple[Loadout, ...]) -> int:
    count = 0
    for attack in TYPES:
        weak = sum(1 for member in members if type_effectiveness(attack, member.fighter.types) > 1)
        if weak >= 2:
            count += 1
    return count


def _lookup_tables(members, opponents, table, scenarios):
    """Average each shield scenario once, then team scoring is just lookups."""
    focus = (1, 1) if (1, 1) in scenarios else scenarios[0]
    mean_of = {}
    focus_of = {}
    seen = set()
    for member in members:
        if member.loadout_id in seen:
            continue
        seen.add(member.loadout_id)
        for opponent in opponents:
            total = 0.0
            for scenario in scenarios:
                result = table[(member.loadout_id, opponent.loadout_id, scenario)]
                total += result.rating
                if scenario == focus:
                    focus_of[(member.loadout_id, opponent.loadout_id)] = result
            mean_of[(member.loadout_id, opponent.loadout_id)] = total / len(scenarios)
    return mean_of, focus_of


def _team_score(order, opponents, opponent_weight, mean_of, focus_of, model):
    weights = model["weights"]
    best_answers = leads = switches = closers = 0.0
    timing_hits = timing_cases = 0.0
    ids = (order[0].loadout_id, order[1].loadout_id, order[2].loadout_id)
    charge_turns = order[1].turns_to_first_charge
    for opponent, weight in opponents:
        oid = opponent.loadout_id
        lead = mean_of[(ids[0], oid)]
        switch = mean_of[(ids[1], oid)]
        closer = mean_of[(ids[2], oid)]
        best_answers += weight * max(lead, switch, closer)
        leads += weight * lead
        switches += weight * switch
        closers += weight * closer
        lead_focus = focus_of[(ids[0], oid)]
        if lead_focus.rating < 500:
            timing_cases += weight
            if charge_turns <= lead_focus.turns:
                timing_hits += weight
    timing = (timing_hits / timing_cases) if timing_cases else 0.0
    best_answer = best_answers / opponent_weight
    penalty = _shared_weaknesses(order)
    score = (
        weights["best_answer"] * best_answer
        + weights["lead"] * (leads / opponent_weight)
        + weights["switch"] * (switches / opponent_weight)
        + weights["closer"] * (closers / opponent_weight)
        + model["timing_weight"] * timing
        - model["shared_weakness_penalty"] * penalty
    )
    return score, {
        "timing_ready_fraction": timing,
        "shared_weaknesses": penalty,
        "best_answer": best_answer,
    }


def _resim(members, opponents, scenarios, chance_seeds=CHANCE_SEEDS, *, db=None):
    table = {}
    needed = {item.loadout_id: item for item in members}
    cells = [(opponent, scenario) for opponent in opponents for scenario in scenarios]
    for key, member in needed.items():
        cached = None if db is None else db.execute(
            "SELECT results FROM team_panels WHERE loadout_id = ?", (key,)
        ).fetchone()
        if cached:
            details = [_Matchup(**row) for row in json.loads(cached[0])]
        else:
            details = [_duel_matchup(member.fighter, foe.fighter, scenario, chance_seeds)
                       for foe, scenario in cells]
            if db is not None:
                with db:
                    _save_panel(db, key, details)
        for (foe, scenario), result in zip(cells, details, strict=True):
            table[key, foe.loadout_id, scenario] = result
    return table


def _weakest_sampled_matchup(order, panel, scenarios, table):
    weakest = None
    for opponent in panel:
        for scenario in scenarios:
            replies = [(member, table[(member.loadout_id, opponent.loadout_id, scenario)]) for member in order]
            member, best = max(replies, key=lambda pair: pair[1].min_rating)
            if weakest is None or best.min_rating < weakest[3].min_rating:
                weakest = opponent, scenario, member, best
    if weakest is None:
        return None
    opponent, scenario, member, best = weakest
    return {
        "opponent": opponent.public(), "shields": list(scenario), "answer": member.public(),
        "sampled_rating_range": [best.min_rating, best.max_rating], "mean_rating": best.rating,
        "samples": best.samples, "wins": best.wins, "losses": best.losses, "ties": best.ties,
        "unresolved": best.samples - best.wins - best.losses - best.ties,
    }


def _collapse_purified_twins(loadouts):
    if not any(item.purified for item in loadouts):
        return loadouts

    def build_key(item):
        return (item.fast, item.charged, item.ivs, item.level, item.cp,
                replace(item.fighter, species_id=""))

    normal = {
        (item.species_id, build_key(item))
        for item in loadouts if not item.purified and not item.shadow
    }
    return tuple(
        item for item in loadouts
        if not (item.purified and "RETURN" not in item.charged
                and (item.species_id.removesuffix("_purified"), build_key(item)) in normal)
    )


@dataclass(frozen=True)
class _KitRange:
    kits: tuple
    ratings: tuple
    solo: float
    children: tuple


def _kit_range(kits, opponents, total, mean_of):
    """Bound a range by its best solo mean and its best answer to each foe."""
    if len(kits) == 1:
        ratings = tuple(mean_of[kits[0].loadout_id, foe.loadout_id] for foe, _ in opponents)
        solo = sum(value * weight for value, (_, weight) in zip(ratings, opponents)) / total
        return _KitRange(kits, ratings, solo, ())
    mid = len(kits) // 2
    left, right = (_kit_range(part, opponents, total, mean_of) for part in (kits[:mid], kits[mid:]))
    return _KitRange(kits, tuple(map(max, left.ratings, right.ratings)),
                     max(left.solo, right.solo), (left, right))


def _competitive_groups(ranges, opponents, total, model, penalty, incumbent):
    """Split the largest range first. All cup score weights are nonnegative."""
    weights = model["weights"]
    roles = sorted(weights[key] for key in ("lead", "switch", "closer"))
    stack = [ranges]
    while stack:
        nodes = stack.pop()
        # Relax the requirement to use the same kit against every opponent.
        # Pair the highest solo mean with the largest role weight, and allow
        # perfect timing. Keep near ties for the exact scorer and stable ties.
        coverage = sum(weight * max(a, b, c) for (_, weight), a, b, c in zip(
            opponents, nodes[0].ratings, nodes[1].ratings, nodes[2].ratings))
        role_score = sum(w * v for w, v in zip(roles, sorted(n.solo for n in nodes)))
        upper = weights["best_answer"] * (coverage / total) + role_score + model["timing_weight"]
        if upper - penalty + 1e-12 * max(1, upper) < incumbent():
            continue
        index = max(range(3), key=lambda i: len(nodes[i].kits))
        if not nodes[index].children:
            yield tuple(node.kits[0] for node in nodes)
        else:
            for child in reversed(nodes[index].children):
                stack.append(nodes[:index] + (child,) + nodes[index + 1:])


def _duelable(item) -> bool:
    fighter = getattr(item, "fighter", None)
    return fighter is not None and hasattr(fighter, "charges") and hasattr(fighter, "fast_type")


def _move_types(kits):
    table = {}
    for kit in kits:
        fighter = getattr(kit, "fighter", None)
        if fighter is None or not hasattr(fighter, "fast_type"):
            continue
        table.setdefault(kit.fast, fighter.fast_type)
        for charge in getattr(fighter, "charges", ()) or ():
            table.setdefault(charge.move_id, charge.move_type)
    return lambda move_id: table.get(move_id)


def _defender_types(kit):
    fighter = getattr(kit, "fighter", None)
    types = getattr(fighter, "types", None) if fighter is not None else None
    return tuple(types or ())


def _absorb_member(member, opponents, scenarios, table, mean_of, focus_of, focus) -> bool:
    for foe, _weight in opponents:
        pair = (member.loadout_id, foe.loadout_id)
        if pair in mean_of and (pair in focus_of or focus is None):
            continue
        total = 0.0
        seen = 0
        for scenario in scenarios:
            result = table.get((member.loadout_id, foe.loadout_id, scenario))
            if result is None:
                return False
            total += result.rating
            seen += 1
            if scenario == focus:
                focus_of[pair] = result
        if not seen:
            return False
        mean_of[pair] = total / seen
    return True


def _core_pairs(overall, pool):
    cores = []
    seen = set()
    sources = [tuple(row["order"]) for row in overall[:8]]
    if len(pool) >= 2:
        sources.append(tuple(pool))
    for members in sources:
        for pair in combinations(members, 2):
            key = tuple(sorted(member.species_id for member in pair))
            if len(set(key)) < 2 or key in seen or sum(member.mega for member in pair) > 1:
                continue
            seen.add(key)
            cores.append(pair)
            if len(cores) >= 6:
                return cores
    return cores


def _discover_teams(pool, by_species, panel, opponents, scenarios, table, mean_of, focus_of,
                    observed_ids, best_order, chance_seeds, overall, surprise_rows):
    """Promote thirds that plug a core's holes, including moves the rank cutoff dropped."""
    empty = {"overall": [], "surprise": [], "duels": 0, "cores": 0}
    if len(pool) < 2 or not panel or not scenarios:
        return empty
    pool_species = {item.species_id for item in pool}
    default_fast = {sid: options[0].fast for sid, options in by_species.items() if options}
    move_type = _move_types(kit for kits in by_species.values() for kit in kits)
    dex_groups = {}
    outsiders = []
    alternates = []
    for sid, options in by_species.items():
        for kit in options:
            dex_groups.setdefault(kit.dex, []).append(kit)
        role = select_role_kits(
            options,
            score_of=lambda kit, ranked=options: -ranked.index(kit),
            move_type=move_type,
            cap=4,
            default_key=(options[0].fast, options[0].charged),
        )
        if sid in pool_species:
            alternates.extend(
                kit for kit in role if kit.fast != options[0].fast or kit.charged != options[0].charged
            )
        else:
            outsiders.extend(role)
    if not outsiders and not alternates:
        return empty
    if len(panel) <= 48:
        meta = list(panel)
    else:
        wanted = pool_species | set(observed_ids)
        meta = [foe for foe in panel if foe.species_id in wanted]
        if len(meta) < 3:
            meta = list(panel[:48])
    cores = _core_pairs(overall, pool)
    if not cores:
        return empty
    duels = 0
    focus = (1, 1) if (1, 1) in scenarios else scenarios[0]
    already = {
        tuple(member.loadout_id for member in row["order"])
        for row in (*overall, *surprise_rows)
    }

    def rating(member, foe, scenario):
        nonlocal duels
        key = (member.loadout_id, foe.loadout_id, scenario)
        found = table.get(key)
        if found is not None:
            return found.rating
        if duels >= 8000 or not _duelable(member) or not _duelable(foe):
            return None
        result = _duel_matchup(member.fighter, foe.fighter, scenario, chance_seeds)
        table[key] = result
        duels += 1
        return result.rating

    def ensure_panel(member) -> bool:
        for foe, _weight in opponents:
            for scenario in scenarios:
                key = (member.loadout_id, foe.loadout_id, scenario)
                if key not in table and rating(member, foe, scenario) is None:
                    return False
        return _absorb_member(member, opponents, scenarios, table, mean_of, focus_of, focus)

    planned = plan_completions(
        cores=cores, outsiders=outsiders, alternates=alternates, opponents=meta, scenarios=scenarios,
        rating=rating, move_type=move_type, defender_types=_defender_types, default_fast=default_fast,
        siblings_of=lambda kit: dex_groups.get(kit.dex, ()),
        allow_mega=any(kit.mega for kits in by_species.values() for kit in kits),
        priority_ids=observed_ids,
    )
    found_overall = []
    found_surprise = []
    for completion in planned["completions"]:
        members = completion["members"]
        if len({member.dex for member in members}) < 3 or sum(member.mega for member in members) > 1:
            continue
        if not all(ensure_panel(member) for member in members):
            continue
        in_pool = completion["filler"].species_id in pool_species
        row = best_order(members, in_pool)
        identity = tuple(member.loadout_id for member in row["order"])
        if identity in already:
            continue
        already.add(identity)
        name = structure_name(row["order"], completion["filler"].species_id)
        tags = list(completion["tags"])
        if name and name not in tags:
            tags.append(name)
        detail = dict(row["detail"])
        detail["discovery"] = {
            "tags": tags,
            "covered": list(completion["covered"]),
            "note": completion["note"],
            "fast_move": completion["filler"].fast,
            "species_id": completion["filler"].species_id,
            "lead_orders_tested": 6,
        }
        row = dict(row, detail=detail)
        if in_pool:
            found_surprise.append(row)
        else:
            found_overall.append(row)
    return {
        "overall": found_overall, "surprise": found_surprise, "duels": duels,
        "cores": planned["cores_scanned"],
    }


def build_teams(loadouts, panel, means, scenarios, model, observed_species, *, chance_seeds=CHANCE_SEEDS, db=None):
    by_species: dict[str, list] = {}
    for loadout in _collapse_purified_twins(loadouts):
        by_species.setdefault(loadout.species_id, []).append(loadout)
    ranked = []
    surprises = {}
    for sid, options in by_species.items():
        options.sort(key=lambda item: (-means.get(item.loadout_id, 0.0), item.loadout_id))
        best = options[0]
        ranked.append(best)
        gap = model["surprise_gap"]
        alts = [
            item for item in options[1:]
            if means.get(item.loadout_id, 0.0) >= means.get(best.loadout_id, 0.0) - gap
        ]
        alts.sort(key=lambda item: (
            0 if item.elite or item.legacy else 1,
            -means.get(item.loadout_id, 0.0),
            item.loadout_id,
        ))
        surprises[sid] = tuple(alts[: model["surprise_per_species"]])
    ranked.sort(key=lambda item: (-means.get(item.loadout_id, 0.0), item.species_id))
    pool = ranked[: model["strong_pool_size"]]
    if len(pool) < 2:
        return [], [], {
            "strong_pool": len(pool), "reason": "fewer_than_two_species",
            "teams_scored": 0, "trios_scored": 0, "observed_opponents_in_pool": 0,
            "hole_fillers_promoted": 0, "discovery_cores": 0, "discovery_duels": 0,
        }

    members = [kit for item in pool for kit in by_species[item.species_id]]
    observations = Counter(observed_species)
    observed_ids = observations.keys() & {item.species_id for item in panel}
    opponents = _panel_weights(panel)
    opponent_weight = sum(weight for _, weight in opponents) or 1.0
    observed = tuple((item, weight * observations[item.species_id])
                     for item, weight in opponents if item.species_id in observed_ids)
    observed_total = sum(observations[sid] for sid in observed_ids)
    observed_weight = model["observed_weight"]
    table = _resim(members, panel, scenarios, chance_seeds, db=db)
    mean_of, focus_of = _lookup_tables(members, panel, table, scenarios)

    # Coverage and role means are linear in opponent weights. Timing is
    # bounded separately because it conditions on losing lead matchups.
    bound_panel = opponents
    if observed and observed_weight:
        bound_panel = tuple(
            (foe, weight * ((1 - observed_weight) / opponent_weight
                            + observed_weight * observations[foe.species_id] / observed_total))
            for foe, weight in opponents
        )
    bound_total = 1.0 if observed and observed_weight else opponent_weight
    ranges = {
        item.species_id: _kit_range(tuple(by_species[item.species_id]), bound_panel, bound_total, mean_of)
        for item in pool
    }

    def best_order(group, surprise):
        best = None
        for order in permutations(group):
            score, detail = _team_score(order, opponents, opponent_weight, mean_of, focus_of, model)
            if observed and observed_weight:
                observed_score, _ = _team_score(order, observed, observed_total, mean_of, focus_of, model)
                score = (1.0 - observed_weight) * score + observed_weight * observed_score
                detail["observed_component"] = observed_score
            if best is None or score > best["score"]:
                best = dict(score=score, order=order, detail=detail, surprise=surprise)
        return best

    overall = []
    surprise_rows = []
    teams_scored = 0
    for trio in combinations(pool, 3):
        if len({item.dex for item in trio}) < 3 or sum(item.mega for item in trio) > 1:
            continue
        # Preserve the separate one-swap diagnostic without restricting the main search.
        diagnostics = {}
        for index, member in enumerate(trio):
            for alt in surprises[member.species_id]:
                group = trio[:index] + (alt,) + trio[index + 1:]
                row = best_order(group, True)
                diagnostics[tuple(item.loadout_id for item in group)] = row
                surprise_rows.append(row)
                teams_scored += 1

        winner = best_order(trio, False)
        teams_scored += 1
        nodes = tuple(ranges[item.species_id] for item in trio)
        penalty = model["shared_weakness_penalty"] * _shared_weaknesses(trio)
        for group in _competitive_groups(nodes, bound_panel, bound_total, model, penalty,
                                         lambda: winner["score"]):
            if group == trio:
                continue
            row = diagnostics.get(tuple(item.loadout_id for item in group))
            if row is None:
                row = best_order(group, False)
                teams_scored += 1
            if row["score"] > winner["score"]:
                winner = row.copy()
        overall.append(winner)
    overall.sort(key=lambda row: -row["score"])
    surprise_rows.sort(key=lambda row: -row["score"])
    discovered = _discover_teams(
        pool, by_species, panel, opponents, scenarios, table, mean_of, focus_of,
        observed_ids, best_order, chance_seeds, overall, surprise_rows,
    )
    discovery_duels = discovered["duels"]
    discovery_cores = discovered["cores"]
    hole_rows = discovered["overall"]
    for row in discovered["surprise"]:
        surprise_rows.append(row)
    surprise_rows.sort(key=lambda row: -row["score"])
    trios_scored = len(overall)
    overall = reserve_results(
        overall, hole_rows, model["top_teams"],
        species_of=lambda row: frozenset(member.species_id for member in row["order"]),
    )
    surprise_rows = surprise_rows[: model["top_surprise_teams"]]
    for row in (*overall, *surprise_rows):
        order = row["order"]
        if observed and not observed_weight:
            score, _ = _team_score(order, observed, observed_total, mean_of, focus_of, model)
            row["detail"]["observed_component"] = score
        row["detail"]["weakest_sampled_matchup"] = _weakest_sampled_matchup(order, panel, scenarios, table)
        row["order"] = [item.public() for item in order]
    return (
        overall,
        surprise_rows,
        {"strong_pool": len(pool), "teams_scored": teams_scored, "trios_scored": trios_scored,
         "observed_opponents_in_pool": len(observed_ids),
         "hole_fillers_promoted": len(hole_rows), "discovery_cores": discovery_cores,
         "discovery_duels": discovery_duels},
    )


def load_observed_species(meta_dir: Path, cup: CupSpec, catalog) -> dict:
    """Format-matched opponent names from the repo's battle-log tables.

    Rows from another cup are ignored. Unresolved names stay unresolved.
    Counts are this file's rows, not a share of the ladder.
    """
    index = species_name_index(catalog)
    wanted = {item.casefold() for item in cup.observed_format_ids}
    teams = []
    unresolved = []
    empty = {
        "teams": [], "species_ids": [], "unresolved": [], "files": [],
        "matched_battles": 0, "lead_counts": {}, "form_counts": {}, "source_kind_counts": {},
        "observed_date_range": None, "undated_battles": 0,
        "note": "No format-matched opponent file was requested or the meta folder is missing.",
    }
    if not wanted or not meta_dir.is_dir():
        return empty
    files = []
    matched = {}
    for path in sorted(meta_dir.glob("*.csv")):
        header = path.read_text(encoding="utf-8").splitlines()[:1]
        if not header or header[0].strip() != ",".join(FIELDS):
            continue
        files.append(path.name)
        for team in parse_csv(path.read_text(encoding="utf-8")):
            if team.league != cup.league or team.format_id.casefold() not in wanted:
                continue
            prior, _ = matched.setdefault(team.identity, (team, path.name))
            if prior != team:
                raise ValueError("Conflicting duplicate source/battle ID in opponent files")
    species_ids = []
    leads = Counter()
    for team, filename in matched.values():
        ids = []
        for order, name in enumerate(team.opponent_team):
            try:
                species_id = resolve_published_name(index, name)
            except ValueError:
                unresolved.append({"battle_id": team.battle_id, "name": name, "file": filename})
                continue
            ids.append(species_id)
            if order == 0:
                leads[species_id] += 1
        species_ids.extend(ids)
        if len(ids) == 3:
            teams.append({"battle_id": team.battle_id, "file": filename, "format_id": team.format_id,
                          "species_ids": ids, "source_kind": team.source_kind})
    dated = [team.observed_date.isoformat() for team, _ in matched.values() if team.observed_date]
    return {
        "teams": teams,
        "species_ids": species_ids,
        "unresolved": unresolved,
        "files": files,
        "matched_battles": len(matched),
        "lead_counts": dict(leads), "form_counts": dict(Counter(species_ids)),
        "source_kind_counts": dict(Counter(team.source_kind for team, _ in matched.values())),
        "observed_date_range": [min(dated), max(dated)] if dated else None,
        "undated_battles": len(matched) - len(dated),
        "note": (
            "These are format-matched rows already stored in data/meta. "
            "They are not a ladder percentage. Moves were not in the files, "
            "so the encounter-weighted diagnostic uses each species' panel movesets. Lead counts describe "
            "these rows only. The default ranking weight for this diagnostic is zero."
        ),
    }


def _identity(cup: CupSpec, loadouts, panel, chance_seeds=CHANCE_SEEDS) -> str:
    """Fingerprint everything a cached duel score depends on.

    Loadout ids alone are not enough: a new Game Master can change a move's
    power or energy, or a species' base stats, without changing any id. The
    fighters hold the exact stats, IVs, level-derived values, and move numbers
    that the duel reads, so they are part of the fingerprint. The engine
    fingerprint (every engine module plus the reviewed supplement) makes a
    change to the duel code start a new cache too, the same rule the
    experiment cache uses.
    """
    payload = {
        "version": CACHE_VERSION,
        "cup": cup.as_public_dict(),
        "loadouts": [item.loadout_id for item in loadouts],
        "panel": [item.loadout_id for item in panel],
        "chance_seeds": chance_seeds,
        "fighters": [repr(item.fighter) for item in loadouts],
        "engine": engine_fingerprint(),
    }
    return sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def _write_summary(path: Path, report: dict) -> None:
    counts = report["counts"]
    lines = [
        f"# {report['cup']['title']}",
        "",
        report["confidence"]["plain_summary"],
        report["confidence"]["recommendation_scope"],
        "",
        f"Scored {counts['loadouts_scored']:,} candidate movesets against "
        f"{counts['panel_loadouts']:,} opponent movesets from {counts['panel_species']:,} forms.",
        f"Form-aware loadouts scored: {counts['form_aware_loadouts']:,}.",
        "",
        "## Best teams in this search",
        "",
    ]
    if "season_overlay" in report:
        lines[2:2] = [f"Season overlay `{report['season_overlay']['season_id']}`.", ""]
    if not report["best_teams"]:
        lines.append("No three-Pokémon team was scored.")
    for index, team in enumerate(report["best_teams"], start=1):
        lines.append(f"{index}. Score {team['score']:.1f}")
        for member in team["order"]:
            moves = ", ".join(member["charged_moves"])
            flags = []
            if member["elite_moves"]:
                flags.append("elite " + ", ".join(member["elite_moves"]))
            if member["legacy_moves"]:
                flags.append("legacy " + ", ".join(member["legacy_moves"]))
            if member["shadow"]:
                flags.append("shadow")
            extra = f" ({'; '.join(flags)})" if flags else ""
            lines.append(
                f"   - {member['name']} {member['fast_move']} / {moves} "
                f"level {member['level']} IVs {member['ivs']} CP {member['cp']}{extra}"
            )
        discovery = team["detail"].get("discovery")
        if discovery:
            lines.append("   - " + discovery["note"] + " (" + ", ".join(discovery["tags"]) + ").")
        weakest = team["detail"]["weakest_sampled_matchup"]
        if weakest:
            opponent = weakest["opponent"]
            low, high = weakest["sampled_rating_range"]
            shields_a, shields_b = weakest["shields"]
            charges = ", ".join(opponent["charged_moves"])
            lines.append(
                f"   - Lowest sampled best answer: {weakest['answer']['name']} against "
                f"{opponent['name']} {opponent['fast_move']} / {charges}, "
                f"{shields_a}–{shields_b} shields, rating range {low:.1f}–{high:.1f}."
            )
        lines.append("")
    title = "Surprise movesets" if not report["usage_counts"] else "Lower-usage and surprise movesets"
    lines.append(f"## {title}")
    lines.append("")
    lines.append(report["surprise_note"])
    lines.append("")
    for index, team in enumerate(report["surprise_teams"], start=1):
        lines.append(f"{index}. Score {team['score']:.1f}")
        for member in team["order"]:
            moves = ", ".join(member["charged_moves"])
            lines.append(f"   - {member['name']} {member['fast_move']} / {moves}")
        lines.append("")
    lines.append("## What was left out")
    lines.append("")
    lines.append(
        f"Special form-change or special-damage movesets left unscored: "
        f"{report['counts']['special_unscored']}."
    )
    for species_id, reason in dict.fromkeys(
        (item["species_id"], item["reason"]) for item in report["special_unscored"]
    ):
        lines.append(f"- `{species_id}` · `{reason}`")
    if report["observed_opponents"]["forms_outside_panel"]:
        forms = ", ".join(report["observed_opponents"]["forms_outside_panel"])
        lines.extend(("", f"Observed forms outside the panel: {forms}."))
    lines.append("")
    lines.append(report["confidence"]["probabilistic_buffs"])
    lines.append(report["confidence"]["panel"])
    lines.append(report["confidence"]["switch_clock"])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_exhaustive(cup_path, output_dir, *, workers: int = 1, meta_dir: Path | None = None,
                  catalog=None, progress: bool = False,
                  chance_samples: int = DEFAULT_CHANCE_SAMPLES, chance_seed: int = 0) -> dict:
    chance_seeds = _chance_panel(chance_samples, chance_seed)
    cup = load_cup(cup_path)
    catalog = catalog or Catalog.pinned()
    cpms = load_reference_cpm()
    loadouts, special, counts = build_pool(catalog, cup, cpms)
    panel = choose_panel(catalog, loadouts)
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    identity = _identity(cup, loadouts, panel, chance_seeds)
    db = _open_cache(output / "scores.sqlite", identity)
    # For small cups every species enters team search. Larger cups persist
    # detailed results only for the selected pool to limit disk usage.
    retain = len({kit.species_id for kit in loadouts}) <= cup.team_model["strong_pool_size"]
    newly = score_pool(loadouts, panel, cup.shield_scenarios, db, workers, progress=progress,
                       chance_seeds=chance_seeds, retain_panels=retain)
    means = _means(db)
    meta = load_observed_species(Path(meta_dir) if meta_dir else _META, cup, catalog)
    best, surprise, team_counts = build_teams(
        loadouts, panel, means, cup.shield_scenarios, cup.team_model, meta.get("species_ids", []),
        chance_seeds=chance_seeds, db=db,
    )
    counts.update(team_counts)
    counts["loadouts_scored"] = len(loadouts)
    panel_forms = {item.species_id for item in panel}
    counts["panel_species"] = len(panel_forms)
    counts["panel_loadouts"] = len(panel)
    counts["newly_scored"] = newly
    gm_sha = sha256(_GM.read_bytes()).hexdigest()
    surprise_note = (
        "No format-matched usage table was found, so this list is not a usage ranking. "
        "A surprise team keeps a moveset that scored close to that Pokémon's best and "
        "is not the top moveset, often an elite or legacy attack. Low usage is not claimed."
        if not meta["matched_battles"] else
        "Opponent rows matched this cup's format. There is still no move-level usage table, "
        "so 'surprise' means a competitive alternate moveset, not a measured rare move."
    )
    report = {
        "cup": cup.as_public_dict(),
        "gamemaster_sha256": gm_sha,
        "counts": counts,
        "special_unscored": list(special),
        "special_unscored_sample": list(special[:30]),
        "best_teams": best,
        "surprise_teams": surprise,
        "surprise_note": surprise_note,
        "observed_opponents": {
            "teams": len(meta["teams"]),
            **{key: meta[key] for key in ("matched_battles", "lead_counts", "form_counts", "source_kind_counts",
                                         "observed_date_range", "undated_battles")},
            "unresolved": meta["unresolved"][:30],
            "forms_outside_panel": sorted(set(meta["species_ids"]) - panel_forms),
            "files": meta["files"],
            "note": meta["note"],
        },
        "usage_counts": {},
        "confidence": {
            "plain_summary": (
                f"{cup.title} at {cup.cp_cap} CP. The search scores supported source-declared kits "
                "under the cup file. It combines independent shield duels into a team score."
            ),
            "not_a_ladder_win_rate": True,
            "eligible_for_strategic_ranking": False,
            "recommendation_scope": (
                "These are exploratory rankings within the modeled panel. "
                "Live eligibility, acquisition and team performance require independent verification."
            ),
            "ivs": "Best stat product at or under the CP cap, from the CP formula. Not a claim about owned IVs.",
            "shields": "The candidate plans attacks and shield use against a known scripted opponent. The fixed opponent shields the earliest incoming charges. Team shields are outside these independent duels.",
            "form_aware_duels": "Cells involving a supported dynamic entry use the native form handlers with one active member per side and the same fixed duel reply and turn cap. Form mechanics remain source models.",
            "switch_timing_model": "off",
            "panel": PANEL_MODEL,
            "probabilistic_buffs": CHANCE_EFFECT_MODEL,
            "chance_sampling": {"samples": chance_samples, "seed": chance_seed,
                                "first_roll": "one draw in each equal-width interval"},
            "chance_seeds": list(chance_seeds),
            "switch_clock": (
                "This score combines independent zero-energy duels. There are no switch actions or switch clock. "
                "The first-charge diagnostic compares the next member's charge time with the losing lead's duel length. "
                f"Its configured score weight is {cup.team_model['timing_weight']:g}."
            ),
            "sources": list(cup.sources),
        },
    }
    if "season_overlay" in catalog.raw:
        report["season_overlay"] = catalog.raw["season_overlay"]
        report["catalog_sha256"] = digest(catalog.raw)
    (output / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    _write_summary(output / "summary.md", report)
    db.close()
    return report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Exhaustive cup moveset and team search")
    parser.add_argument("--cup", required=True, help="Path to a cup JSON file")
    parser.add_argument("--output-dir", required=True, help="Directory for the SQLite cache and the report")
    parser.add_argument("--season", choices=SEASONS, help="Apply a reviewed season data overlay")
    parser.add_argument("--workers", type=int, default=0, help="Processes for 1v1 scoring. 0 picks up to 4.")
    parser.add_argument("--meta-dir", default=str(_META), help="Folder of opponent CSV files")
    parser.add_argument("--chance-samples", type=int, default=DEFAULT_CHANCE_SAMPLES,
                        help="Seeded trajectories per stochastic matchup (1–512)")
    parser.add_argument("--chance-seed", type=int, default=0,
                        help="Seed for first-roll stratification; change it to check rank sensitivity")
    args = parser.parse_args(argv)
    workers = args.workers if args.workers > 0 else min(4, os.cpu_count() or 1)
    report = run_exhaustive(
        args.cup, args.output_dir, workers=workers, meta_dir=Path(args.meta_dir), progress=True,
        chance_samples=args.chance_samples, chance_seed=args.chance_seed,
        catalog=Catalog.pinned(season=args.season) if args.season else None,
    )
    print(report["confidence"]["plain_summary"])
    print(f"Movesets scored: {report['counts']['loadouts_scored']}")
    print(f"Wrote {args.output_dir}/summary.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

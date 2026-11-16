"""Search every cup-legal Pokémon and moveset, then build teams from the strong ones.

The species, moves, stats, and cup bans come from the pinned Game Master plus
the cup JSON. Popularity never removes a moveset. A moveset is removed only
when another moveset on the same Pokémon strictly dominates it.

The 1v1 score is a shield duel. The team score adds coverage, a lead/switch/
closer order, and a simple switch-timing check. Those team weights are a model.
The report says so. It is not a ladder win rate.

Runs can stop and continue. Finished 1v1 scores stay in a SQLite file in the
output directory. A changed cup or a changed moveset list will not reuse an
old file; pick a new output directory instead.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import sys

from .catalog import Catalog, battle_stats, load_reference_cpm
from .cup_config import CupSpec, eligible_species, load_cup, species_name_index
from .iv_analysis import iv_options
from .meta_opponent_log import FIELDS, parse_csv
from .moveset_dominance import prune_movesets, static_panel_score
from .shield_duel import FORM_ENTRIES, Fighter, duel, make_fighter, timing_disclosure
from .special_adapters import form_configuration, special_state

from research_engine.battle_state_core import Move, type_effectiveness
from research_engine.type_chart import TYPES

CACHE_VERSION = "exhaustive-duel-7"
_GM = Path(__file__).resolve().parent.parent / "data" / "pvpoke" / "gamemaster.json"
_META = Path(__file__).resolve().parent.parent / "data" / "meta"
_WORKER: dict = {}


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


def _init_worker(panel, scenarios):
    _WORKER["panel"] = panel
    _WORKER["scenarios"] = scenarios


def _score_loadout(payload):
    loadout_id, fighter = payload
    panel = _WORKER["panel"]
    scenarios = _WORKER["scenarios"]
    totals = {scenario: 0.0 for scenario in scenarios}
    wins = {scenario: 0 for scenario in scenarios}
    losses = {scenario: 0 for scenario in scenarios}
    loss_turns = {scenario: 0 for scenario in scenarios}
    n = 0
    for opponent in panel:
        n += 1
        for scenario in scenarios:
            result = duel(fighter, opponent, scenario[0], scenario[1])
            totals[scenario] += result.rating
            for probability, physical in result.outcomes:
                if physical.winner == "a":
                    wins[scenario] += probability
                else:
                    losses[scenario] += probability
                    loss_turns[scenario] += probability * physical.turns
    rows = []
    for scenario in scenarios:
        count = n or 1
        rows.append((
            loadout_id,
            f"{scenario[0]}-{scenario[1]}",
            totals[scenario] / count,
            wins[scenario],
            count,
            (loss_turns[scenario] / losses[scenario]) if losses[scenario] else None,
        ))
    return rows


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
        raise ValueError(
            "This output directory was built for a different cup or moveset list. "
            "Leave it in place and choose a new --output-dir."
        )
    if row is None:
        db.execute("INSERT INTO meta (k, v) VALUES ('identity', ?)", (identity,))
        db.execute("INSERT INTO meta (k, v) VALUES ('version', ?)", (CACHE_VERSION,))
        db.commit()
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
        if pokemon.get("formChange") and sid not in FORM_ENTRIES:
            special.append({
                "species_id": sid,
                "reason": "form_change_not_scored_by_the_ordinary_duel",
            })
            continue
        unsupported_public = [
            {"move_id": mid, "damage_method": catalog.moves[mid]["damageMethod"]}
            for mid in pokemon["chargedMoves"] if catalog.moves[mid].get("damageMethod")
        ]
        if unsupported_public:
            special.append({
                "species_id": sid,
                "reason": "unsupported_public_damage_method",
                "moves": unsupported_public,
            })
            continue
        floor_level = float(pokemon.get("levelFloor") or 1)
        try:
            floor_stats = battle_stats(pokemon, (0, 0, 0), floor_level, cpms)
        except ValueError:
            cannot_fit += 1
            continue
        # CP rises with level and IVs. If even 0/0/0 at the floor is over the
        # cap, no spread fits. This is the CP formula, not a ban list.
        if floor_stats.cp > cup.cp_cap:
            cannot_fit += 1
            continue
        sets = catalog.move_sets(sid, include_one_charge_variants=True)
        kept, removed = prune_movesets(sets, catalog.moves)
        dropped += removed
        try:
            summary = iv_options(
                pokemon, cpms, cp_cap=cup.cp_cap, max_level=cup.max_level, top_n=1,
            )
        except ValueError:
            cannot_fit += 1
            continue
        stats = summary.top_stat_product
        if stats is None:
            cannot_fit += 1
            continue
        tags = set(pokemon.get("tags") or ())
        if pokemon.get("formChange"):
            special_state(catalog, sid)
        forms = form_configuration(catalog, sid, stats, cpms, cup.cp_cap)
        public_charged = tuple(Move.from_gm(catalog.moves[mid]) for mid in pokemon["chargedMoves"])
        for moveset in kept:
            fast = Move.from_gm(catalog.moves[moveset.fast_move])
            charged_moves = tuple(Move.from_gm(catalog.moves[move]) for move in moveset.charged_moves)
            if fast.damage_method or any(move.damage_method for move in charged_moves):
                special.append({
                    "species_id": sid,
                    "fast_move": moveset.fast_move,
                    "charged_moves": list(moveset.charged_moves),
                    "reason": "special_damage_method_not_scored",
                })
                continue
            fighter = make_fighter(
                sid, tuple(pokemon["types"]), stats.attack, stats.defense, stats.hp,
                "shadow" in tags, fast, charged_moves, public_charged=public_charged, **forms,
            )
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
            ))
    exclusion_counts = dict(exclusion_counts)
    exclusion_counts["cannot_fit_under_cp"] = cannot_fit
    exclusion_counts["dominated_movesets_removed"] = dropped
    exclusion_counts["special_unscored"] = len(special)
    return tuple(loadouts), tuple(special), exclusion_counts


def choose_panel(catalog, loadouts: tuple[Loadout, ...], *, limit: int = 3) -> tuple[Loadout, ...]:
    """Up to three non-dominated movesets per species.

    The best static damage/energy score is kept. Other sets are kept when they
    score at least 85% of that best, or when the second set brings a different
    charged-move pair. Usage is not an input. Every moveset is still scored
    against this panel.
    """
    groups: dict[str, list] = {}
    for loadout in loadouts:
        pokemon = catalog.species[loadout.species_id]
        fast = catalog.moves[loadout.fast]
        charged = [catalog.moves[move] for move in loadout.charged]
        score = static_panel_score(fast, charged, pokemon["types"])
        groups.setdefault(loadout.species_id, []).append((score, loadout))
    chosen = []
    for options in groups.values():
        options.sort(key=lambda item: (-item[0], item[1].fast, item[1].charged))
        best = options[0][0]
        kept = []
        seen_charged = set()
        for score, loadout in options:
            charged_key = tuple(loadout.charged)
            close = best <= 0 or score >= best * 0.85
            adds_pair = charged_key not in seen_charged and len(kept) == 1
            if not kept or (len(kept) < limit and (close or adds_pair)):
                kept.append(loadout)
                seen_charged.add(charged_key)
        chosen.extend(kept)
    return tuple(chosen)


def collapse_purified(loadouts) -> tuple[tuple, int]:
    """Drop a purified copy that has the same kit and IVs and no Return.

    A purified form with Return, or with different IVs or level, stays.
    """
    normals = {
        (item.species_id, item.fast, tuple(item.charged), tuple(item.ivs), item.level): item
        for item in loadouts if not item.purified
    }
    kept = []
    folded = 0
    for item in loadouts:
        if item.purified and "RETURN" not in item.charged:
            base = item.species_id.removesuffix("_purified")
            key = (base, item.fast, tuple(item.charged), tuple(item.ivs), item.level)
            if key in normals:
                folded += 1
                continue
        kept.append(item)
    return tuple(kept), folded


def score_pool(loadouts, panel, scenarios, db, workers: int, progress: bool = False) -> int:
    scenario_count = len(scenarios)
    done = _done_ids(db, scenario_count)
    pending = [(item.loadout_id, item.fighter) for item in loadouts if item.loadout_id not in done]
    if not pending:
        return 0
    fighters = [item.fighter for item in panel]

    def store(batch):
        db.executemany(
            "INSERT OR REPLACE INTO scores VALUES (?, ?, ?, ?, ?, ?)",
            batch,
        )
        db.commit()

    if workers <= 1:
        _init_worker(fighters, scenarios)
        batch = []
        for index, payload in enumerate(pending, start=1):
            batch.extend(_score_loadout(payload))
            if index % 25 == 0:
                store(batch)
                batch = []
                if progress:
                    print(f"scored {index} of {len(pending)} new movesets", file=sys.stderr)
        if batch:
            store(batch)
        return len(pending)

    batch = []
    finished = 0
    with ProcessPoolExecutor(
        max_workers=workers, initializer=_init_worker, initargs=(fighters, scenarios),
    ) as pool:
        for rows in pool.map(_score_loadout, pending, chunksize=8):
            batch.extend(rows)
            finished += 1
            if finished % 25 == 0:
                store(batch)
                batch = []
                if progress:
                    print(f"scored {finished} of {len(pending)} new movesets", file=sys.stderr)
    if batch:
        store(batch)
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
                result = table[(member.loadout_id, opponent.species_id, scenario)]
                total += result.rating
                if scenario == focus:
                    focus_of[(member.loadout_id, opponent.species_id)] = result
            mean_of[(member.loadout_id, opponent.species_id)] = total / len(scenarios)
    return mean_of, focus_of


def _team_score(order, opponents, mean_of, focus_of, model):
    weights = model["weights"]
    leads = []
    switches = []
    closers = []
    timing_hits = 0
    timing_cases = 0
    ids = (order[0].loadout_id, order[1].loadout_id, order[2].loadout_id)
    charge_turns = order[1].turns_to_first_charge
    for opponent in opponents:
        sid = opponent.species_id
        lead = mean_of[(ids[0], sid)]
        switch = mean_of[(ids[1], sid)]
        closer = mean_of[(ids[2], sid)]
        leads.append(lead)
        switches.append(switch)
        closers.append(closer)
        lead_focus = focus_of[(ids[0], sid)]
        if lead_focus.rating < 500:
            timing_cases += 1
            if charge_turns <= lead_focus.turns:
                timing_hits += 1
    timing = (timing_hits / timing_cases) if timing_cases else 0.0
    penalty = _shared_weaknesses(order)
    score = (
        weights["lead"] * _avg(leads)
        + weights["switch"] * _avg(switches)
        + weights["closer"] * _avg(closers)
        + model["timing_weight"] * timing
        - model["shared_weakness_penalty"] * penalty
    )
    return score, {
        "timing_ready_fraction": timing,
        "shared_weaknesses": penalty,
        "role_duel_means": {"lead": _avg(leads), "switch": _avg(switches),
                            "closer": _avg(closers)},
    }


def _avg(values) -> float:
    return sum(values) / len(values) if values else 0.0


def _resim(members, opponents, scenarios):
    table = {}
    needed = {item.loadout_id: item for item in members}
    for member in needed.values():
        for opponent in opponents:
            for scenario in scenarios:
                table[(member.loadout_id, opponent.species_id, scenario)] = duel(
                    member.fighter, opponent.fighter, scenario[0], scenario[1])
    return table


def build_teams(loadouts, panel, means, scenarios, model, observed_species):
    by_species: dict[str, list] = {}
    for loadout in loadouts:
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
    if len(pool) < 3:
        return [], [], {"strong_pool": len(pool), "reason": "fewer_than_three_species"}

    members = list(pool)
    for sid in [item.species_id for item in pool]:
        members.extend(surprises.get(sid, ()))
    # Observed opponents use the same panel representative when the species is legal.
    panel_by_species = {item.species_id: item for item in panel}
    observed = [panel_by_species[sid] for sid in observed_species if sid in panel_by_species]
    opponents = list(panel_by_species.values())
    table = _resim(members, opponents, scenarios)
    mean_of, focus_of = _lookup_tables(members, opponents, table, scenarios)
    from itertools import combinations, permutations
    overall = []
    surprise_rows = []
    pool_ids = {item.species_id: item for item in pool}
    for trio in combinations(pool, 3):
        if len({item.dex for item in trio}) < 3:
            continue
        candidates = [trio]
        for index, member in enumerate(trio):
            for alt in surprises.get(member.species_id, ()):
                swapped = list(trio)
                swapped[index] = alt
                candidates.append(tuple(swapped))
        for group in candidates:
            if len({item.species_id for item in group}) < 3:
                continue
            if len({item.dex for item in group}) < 3:
                continue
            best_order = None
            best_score = None
            best_detail = None
            for order in permutations(group):
                score, detail = _team_score(order, opponents, mean_of, focus_of, model)
                if observed:
                    observed_score, _ = _team_score(order, observed, mean_of, focus_of, model)
                    weight = model["observed_weight"]
                    score = (1.0 - weight) * score + weight * observed_score
                    detail = dict(detail)
                    detail["observed_component"] = observed_score
                if best_score is None or score > best_score:
                    best_score = score
                    best_order = order
                    best_detail = detail
            row = {
                "score": best_score,
                "order": [item.public() for item in best_order],
                "detail": best_detail,
                "surprise": any(item.loadout_id != pool_ids[item.species_id].loadout_id
                                for item in best_order),
            }
            if row["surprise"]:
                surprise_rows.append(row)
            else:
                overall.append(row)
    overall = distinct_by_dex(overall)
    surprise_rows = distinct_by_dex(surprise_rows)
    scored = len(overall) + len(surprise_rows)
    return (
        overall[: model["top_teams"]],
        surprise_rows[: model["top_surprise_teams"]],
        {"strong_pool": len(pool), "teams_scored": scored,
         "observed_opponents_in_pool": len(observed)},
    )


def distinct_by_dex(rows: list[dict]) -> list[dict]:
    """Keep the highest-scoring form of each Pokédex trio.

    Shadow, normal, and purified copies of the same three species collapse
    to one row. Different moves on that same trio also collapse to the winner.
    """
    best = {}
    for row in rows:
        key = tuple(sorted(member["dex"] for member in row["order"]))
        current = best.get(key)
        if current is None or row["score"] > current["score"]:
            best[key] = row
    return sorted(best.values(), key=lambda row: -row["score"])


def _attach_classification(cup_id: str, teams: list[dict]) -> dict:
    """Copy class and role percentages onto reported members. They do not change the duel score."""
    from .classification_loader import load_moveset_roles, load_species_stats
    try:
        species = {row["species_id"]: row for row in load_species_stats(cup_id)}
        roles = {
            (row["species_id"], row["fast_move"], row["charged_moves"]): row
            for row in load_moveset_roles(cup_id)
        }
    except (FileNotFoundError, KeyError, ValueError):
        return {"loaded": False, "reason": "no classification table for this cup"}
    for team in teams:
        for member in team["order"]:
            charged = "/".join(member["charged_moves"])
            role = roles.get((member["species_id"], member["fast_move"], charged))
            spec = species.get(member["species_id"])
            member["classification"] = {
                "glass_cannon_pct": None if spec is None else spec.get("glass_cannon_pct"),
                "bulky_pct": None if spec is None else spec.get("bulky_pct"),
                "tank_pct": None if spec is None else spec.get("tank_pct"),
                "balanced_pct": None if spec is None else spec.get("balanced_pct"),
                "lead_pct": None if role is None else role.get("lead_pct"),
                "safe_swap_pct": None if role is None else role.get("safe_swap_pct"),
                "closer_pct": None if role is None else role.get("closer_pct"),
                "note": "Read from the classification tables. Not added into the duel score.",
            }
    return {"loaded": True, "species": len(species), "movesets": len(roles)}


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
        "note": "No format-matched opponent file was requested or the meta folder is missing.",
    }
    if not wanted or not meta_dir.is_dir():
        return empty
    files = []
    for path in sorted(meta_dir.glob("*.csv")):
        header = path.read_text(encoding="utf-8").splitlines()[:1]
        if not header or header[0].strip() != ",".join(FIELDS):
            continue
        files.append(path.name)
        for team in parse_csv(path.read_text(encoding="utf-8")):
            if team.league != cup.league or team.format_id.casefold() not in wanted:
                continue
            ids = []
            failed = False
            for name in team.opponent_team:
                try:
                    from .cup_config import resolve_published_name
                    ids.append(resolve_published_name(index, name))
                except ValueError:
                    unresolved.append({"battle_id": team.battle_id, "name": name, "file": path.name})
                    failed = True
            if not failed:
                teams.append({
                    "battle_id": team.battle_id,
                    "file": path.name,
                    "format_id": team.format_id,
                    "species_ids": ids,
                    "source_kind": team.source_kind,
                })
    species_ids = []
    for team in teams:
        species_ids.extend(team["species_ids"])
    return {
        "teams": teams,
        "species_ids": species_ids,
        "unresolved": unresolved,
        "files": files,
        "note": (
            "These are format-matched rows already stored in data/meta. "
            "They are not a ladder percentage. Moves were not in the files, "
            "so a team score uses that species' panel moveset."
        ),
    }


def _identity(cup: CupSpec, loadouts, panel) -> str:
    payload = {
        "version": CACHE_VERSION,
        "cup": cup.as_public_dict(),
        "loadouts": [item.loadout_id for item in loadouts],
        "panel": [item.loadout_id for item in panel],
    }
    return sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def _write_summary(path: Path, report: dict) -> None:
    lines = [
        f"# {report['cup']['title']}",
        "",
        report["confidence"]["plain_summary"],
        "",
        "## Best teams in this search",
        "",
    ]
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
        lines.append("   Separate 1v1 means (lead / switch / closer): " +
                     " / ".join(f"{team['detail']['role_duel_means'][role]:.1f}"
                                for role in ("lead", "switch", "closer")))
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
    lines.append(
        "Charged Attack timing in the team score uses engine turns, including the "
        "Game Master turn count. It is not a measured animation clock. See issue #119."
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_exhaustive(cup_path, output_dir, *, workers: int = 1, meta_dir: Path | None = None,
                  catalog=None, progress: bool = False) -> dict:
    cup = load_cup(cup_path)
    catalog = catalog or Catalog.pinned()
    cpms = load_reference_cpm()
    loadouts, special, counts = build_pool(catalog, cup, cpms)
    panel, folded_panel = collapse_purified(choose_panel(catalog, loadouts))
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    identity = _identity(cup, loadouts, panel)
    db = _open_cache(output / "scores.sqlite", identity)
    newly = score_pool(loadouts, panel, cup.shield_scenarios, db, workers, progress=progress)
    means = _means(db)
    meta = load_observed_species(Path(meta_dir) if meta_dir else _META, cup, catalog)
    team_loadouts, folded_teams = collapse_purified(loadouts)
    best, surprise, team_counts = build_teams(
        team_loadouts, panel, means, cup.shield_scenarios, cup.team_model, meta.get("species_ids", []),
    )
    classification = _attach_classification(cup.cup_id, best + surprise)
    counts.update(team_counts)
    counts["loadouts_scored"] = len(loadouts)
    counts["panel_movesets"] = len(panel)
    counts["panel_species"] = len({item.species_id for item in panel})
    counts["purified_folded"] = folded_teams + folded_panel
    counts["newly_scored"] = newly
    gm_sha = sha256(_GM.read_bytes()).hexdigest()
    surprise_note = (
        "No format-matched usage table was found, so this list is not a usage ranking. "
        "A surprise team keeps a moveset that scored close to that Pokémon's best and "
        "is not the top moveset, often an elite or legacy attack. Low usage is not claimed."
        if not meta["teams"] else
        "Opponent rows matched this cup's format. There is still no move-level usage table, "
        "so 'surprise' means a competitive alternate moveset, not a measured rare move."
    )
    report = {
        "cup": cup.as_public_dict(),
        "gamemaster_sha256": gm_sha,
        "counts": counts,
        "special_unscored_sample": list(special[:30]),
        "special_unscored": list(special),
        "best_teams": best,
        "surprise_teams": surprise,
        "surprise_note": surprise_note,
        "observed_opponents": {
            "teams": len(meta["teams"]),
            "unresolved": meta["unresolved"][:30],
            "files": meta["files"],
            "note": meta["note"],
        },
        "usage_counts": {},
        "confidence": {
            "timing": timing_disclosure(),
            "plain_summary": (
                f"{cup.title} at {cup.cp_cap} CP. Every released Pokémon that passes the "
                "cup file was given its legal movesets. Only strictly worse movesets were "
                "removed. Scores combine separate 1v1 means (lead 0.40, switch 0.30, closer 0.30 by default) plus labeled timing/weakness terms. Each duel has its own shields; this is not a shared-resource 3v3 or a ladder win rate."
            ),
            "not_a_ladder_win_rate": True,
            "ivs": "Best stat product at or under the CP cap, from the CP formula. Not a claim about owned IVs.",
            "shields": (
                "Shield model: an affordable source-possible lethal charge is shielded, "
                "using the scenario's known energy and the full source move pool, not "
                "the private queued move. Otherwise the throw is called. Unknown move "
                "options are labeled and conservatively shielded. Energy is a supplied "
                "scenario assumption, not an estimate from recordings. "
                "Battle logs do not record shield presses, so this is a model."
            ),
            "move_effects": "Chance below 100% shifts stages by chance times the printed stages. That is an expected-value model.",
            "cmp": "Higher Attack throws first. Niantic resolves exact Attack ties randomly. By default duel evaluates both orders at every tie and reports the expected value plus conditional branch outcomes. cmp_seed explicitly selects a reproducible single branch; fight_three forwards and discloses this option and tied pairings.",
            "panel": "Up to three non-dominated movesets per species, by damage/energy and charged-move pair. Not a usage ranking.",
            "classification": classification,
            "probabilistic_buffs": (
                "Chance below 100% shifts stages by chance times the printed stages. "
                "This is a fractional expected-value model, not a random proc; "
                "guaranteed effects apply in full."
            ),
            "switch_clock": "Team timing uses engine turns and the legacy 90-turn switch clock. Real animation time is not solved (issue #119).",
            "sources": list(cup.sources),
        },
    }
    (output / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    _write_summary(output / "summary.md", report)
    db.close()
    return report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Exhaustive cup moveset and team search")
    parser.add_argument("--cup", required=True, help="Path to a cup JSON file")
    parser.add_argument("--output-dir", required=True, help="Directory for the SQLite cache and the report")
    parser.add_argument("--workers", type=int, default=0, help="Processes for 1v1 scoring. 0 picks up to 4.")
    parser.add_argument("--meta-dir", default=str(_META), help="Folder of opponent CSV files")
    args = parser.parse_args(argv)
    workers = args.workers if args.workers > 0 else min(4, os.cpu_count() or 1)
    report = run_exhaustive(
        args.cup, args.output_dir, workers=workers, meta_dir=Path(args.meta_dir), progress=True,
    )
    print(report["confidence"]["plain_summary"])
    print(f"Movesets scored: {report['counts']['loadouts_scored']}")
    print(f"Wrote {args.output_dir}/summary.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

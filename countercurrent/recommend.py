"""Recommend ordered Pokémon GO teams from a local Poké Genie export."""

import argparse
from collections import Counter, defaultdict
import csv
import json
from math import gcd
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from research_engine.battle_state_core import SpecialMechanicRequired

from . import battle_log, box, box_query
from .catalog import Catalog, battle_stats
from .cup_config import eligible_species, load_cup
from .experiment_cache import ExperimentCache
from .experiments import modeled_member, modeled_stats, parse_build
from .lead_duel import duel
from .moveset_dominance import prune_movesets, static_panel_score
from .pokegenie_storage import Projections, normalized, private_path, read_scans
from .rulesets import require_format_forms, require_released, ruleset_preflight
from .search_strings import _load_cup
from .team_discovery import promote_past_cutoff, select_role_kits


def baseline_kits(report, fmt):
    """Prioritize each species by its first appearance in the saved rankings."""
    if not isinstance(report, dict) or report.get("format") != fmt:
        raise ValueError(f"Expected a saved {fmt} Box report")
    kits = {}
    try:
        for row in box_query.saved_rows(report):
            if len(row["team"]) != 3:
                raise ValueError("Expected three members in each ranked team")
            for build in row["team"]:
                kits.setdefault(build["species_id"], build)
    except (KeyError, TypeError, IndexError, ZeroDivisionError) as error:
        raise ValueError("Invalid saved Box report") from error
    if not kits:
        raise ValueError("Saved Box report has no ranked teams")
    return kits


def scan_pool(scans, projections, rules, cup, allowed, ranked, reference, limit):
    catalog, cpms = projections.catalog, projections.cpms
    priorities = {sid: rank for rank, sid in enumerate(ranked)}
    names = defaultdict(set)
    for mid, record in catalog.moves.items():
        names[normalized(record["name"])].add(mid)

    def move_id(value):
        if value in catalog.moves:
            return value
        matches = names[normalized(value)]
        if len(matches) != 1:
            raise ValueError("Unresolved move name")
        return next(iter(matches))
    pool, excluded = {}, Counter()
    for scan in scans:
        sid = projections.identify(scan)
        if sid is None:
            excluded["unresolved form"] += 1
            continue
        record = catalog.species[sid]
        if allowed is not None and sid not in allowed:
            excluded["outside cup rules"] += 1
            continue
        levels = [level for level in scan.levels
                  if (stats := battle_stats(record, scan.ivs, level, cpms)).cp == scan.cp
                  and stats.hp == scan.hp]
        if len(levels) != 1:
            excluded["unresolved specimen level"] += 1
            continue
        level, = levels
        if cup and level > cup.max_level:
            excluded["above cup level limit"] += 1
            continue

        fast, charge, second = (scan.raw.get(key, "") for key in
                                ("Fast Move", "Charge Move", "Charge Move 2"))
        supplied = bool(fast or charge or second)
        try:
            if supplied:
                if not (fast and charge):
                    raise ValueError("Incomplete CSV move slots")
                kit = dict(fast_move=move_id(fast),
                           charged_moves=[move_id(value) for value in (charge, second) if value])
            else:
                kit = ranked.get(sid) or reference.get(sid)
                if kit is None:
                    excluded["no saved kit"] += 1
                    continue
            build = parse_build(catalog, dict(species_id=sid, fast_move=kit["fast_move"],
                                              charged_moves=kit["charged_moves"],
                                              ivs=list(scan.ivs), level=level))
            require_released(catalog, [sid], rules["eligibility_mode"], context="Recommend")
            require_format_forms(catalog, [sid], rules, context="Recommend")
            stats = modeled_stats(record, build, cpms, rules)
            modeled_member(catalog, build, cpms, ruleset=rules)
        except (KeyError, ValueError, SpecialMechanicRequired):
            excluded["ineligible build or unsupported moves"] += 1
            continue
        key = (priorities.get(sid, len(priorities)), not supplied,
               -(stats.attack * stats.defense * stats.hp), scan.index)
        # Keep one copy per exact form. Box enforces one Pokédex identity per trio.
        if sid not in pool or key < pool[sid][0]:
            pool[sid] = (key, build, scan.index, "csv" if supplied else "saved kit")
    return sorted(pool.values())[:limit], dict(sorted(excluded.items())), len(pool)


def blend_panel(historical, local):
    """Give the historical and local panels equal total weight when both exist."""
    for rows in (historical, local):
        if not isinstance(rows, list) or any(
                not isinstance(row, dict) or not isinstance(row.get("team"), list)
                or type(row.get("weight", 1)) is not int or row.get("weight", 1) < 1
                for row in rows):
            raise ValueError("Expected an ordered team panel with positive integer weights")
    historic_weight = sum(row.get("weight", 1) for row in historical)
    local_weight = sum(row.get("weight", 1) for row in local)
    if not historic_weight:
        raise ValueError("Historical opponent panel must contain at least one team")
    if not local_weight:
        return historical
    divisor = gcd(historic_weight, local_weight)
    return [dict(row, weight=row.get("weight", 1) * multiplier)
            for rows, multiplier in ((historical, local_weight // divisor),
                                     (local, historic_weight // divisor))
            for row in rows]


def recovery_rank(rows, catalog):
    """Select up to three distinct trios that won from a modeled losing lead."""
    ranked = []
    for row in rows:
        if not row["recovery_wins"]:
            continue
        overall, recovery = row["score"], row["recovery_rate"]
        balance = 2 * overall * recovery / (overall + recovery)
        ranked.append(dict(row, balance_score=balance))
    ranked.sort(key=lambda row: (-row["balance_score"], -row["score"], -row["recovery_wins"]))
    seen, chosen = set(), []
    for row in ranked:
        keys = frozenset(catalog.species[member["species_id"]]["dex"] for member in row["team"])
        if keys not in seen:
            seen.add(keys)
            chosen.append(row)
            if len(chosen) == 3:
                break
    return chosen


def _panel_species(panel_path, catalog):
    rows = box.load_sample(panel_path)
    found = []
    for row in rows:
        team = row["team"] if isinstance(row, dict) else row
        for item in team:
            sid = item if isinstance(item, str) else item.get("species_id")
            if sid in catalog.species and sid not in found:
                found.append(sid)
    return found


def _covering_build(catalog, build, basis, breakers, cpms, rules):
    """Keep CSV moves. Otherwise try a role alternate when it answers more breakers."""
    if basis == "csv" or not breakers:
        return build, 0, basis
    sets = catalog.move_sets(build.species_id)
    kept, _removed = prune_movesets(sets, catalog.moves)
    chosen = select_role_kits(
        kept,
        score_of=lambda move_set: static_panel_score(
            catalog.moves[move_set.fast_move],
            [catalog.moves[move] for move in move_set.charged_moves],
            catalog.species[build.species_id]["types"],
        ),
        move_type=lambda move_id: catalog.moves[move_id]["type"],
        cap=3,
        default_key=(build.fast_move, tuple(build.charged_moves)),
    )
    best_build, best_won, best_basis = build, -1, basis
    for move_set in chosen:
        try:
            candidate = parse_build(catalog, {
                "species_id": build.species_id, "fast_move": move_set.fast_move,
                "charged_moves": list(move_set.charged_moves),
                "ivs": list(build.ivs), "level": build.level,
            })
        except (ValueError, KeyError, TypeError):
            continue
        won = 0
        for enemy in breakers:
            if duel(catalog, candidate, enemy, cpms, rules, 1) != "LL":
                won += 1
        label = basis if candidate.fast_move == build.fast_move and candidate.charged_moves == build.charged_moves else "alternate moveset"
        if won > best_won:
            best_build, best_won, best_basis = candidate, won, label
    return best_build, max(best_won, 0), best_basis


def _promote_owned(full, limit, catalog, rules, cpms, panel_path, kits):
    """Add up to two owned forms the rank shortlist dropped, if they cover its holes."""
    head = list(full[:limit])
    tail = list(full[limit:])
    if len(head) < 2 or not tail:
        return head, []
    core = [head[0][1], head[1][1]]
    breakers = []
    for sid in _panel_species(panel_path, catalog)[:12]:
        kit = kits.get(sid)
        if not kit:
            continue
        try:
            enemy = parse_build(catalog, kit if "species_id" in kit else dict(kit, species_id=sid))
        except (ValueError, KeyError, TypeError):
            continue
        if all(duel(catalog, member, enemy, cpms, rules, 1) == "LL" for member in core):
            breakers.append(enemy)
        if len(breakers) >= 4:
            break
    if not breakers:
        return head, []
    coverage = {}
    rewritten = {row[1].species_id: row for row in full}
    for _key, build, index, basis in tail[:40]:
        chosen, won, label = _covering_build(catalog, build, basis, breakers, cpms, rules)
        coverage[build.species_id] = won
        rewritten[build.species_id] = (_key, chosen, index, label)
    ordered = [row[1].species_id for row in full]
    _kept, added = promote_past_cutoff(ordered, coverage, limit=limit, extra=2)
    promoted = [rewritten[sid] for sid in added]
    return head + promoted, added


def recommend(input_path, fmt, *, cup=None, baseline=None, panel=None, log=None, limit=5):
    if cup is None and fmt in box_query.PRESETS:
        cup = load_cup(box_query.PRESETS[fmt])
    catalog = Catalog.pinned(season=box.SEASON)
    projections = Projections(catalog)
    rules = ruleset_preflight(dict(format_id=fmt, ruleset_id=box.FORMATS[fmt]), catalog=catalog)
    if cup and (cup.league, cup.cp_cap, cup.allow_megas) != (
            rules["league"], rules["cp_cap"], rules["mega_allowed"]):
        raise ValueError("Cup must match a supported Box format, CP cap and Mega setting")
    allowed = {p["speciesId"] for p in eligible_species(catalog, cup)[0]} if cup else None
    label = cup.cup_id if cup else fmt
    saved = box.EXAMPLES / "meta" / f"{label}.json"
    baseline = baseline or (saved if saved.is_file() else box.EXAMPLES / "meta" / f"{fmt}.json")
    panel = panel or box.EXAMPLES / f"{label}.json"
    source = box.read(baseline)
    ranked = baseline_kits(source, fmt)
    if source.get("cup") and source["cup"] != (cup.cup_id if cup else None):
        raise ValueError("Saved baseline names a different cup")
    with private_path(input_path).open(encoding="utf-8-sig", newline="") as stream:
        full, excluded, eligible_forms = scan_pool(
            read_scans(stream), projections, rules, cup, allowed, ranked,
            box.reference_kits(rules["league"]), 10**9)
    kits = box.reference_kits(rules["league"])
    pool, hole_fillers = _promote_owned(full, limit, catalog, rules, projections.cpms, panel, kits)
    builds = [build for _, build, _, _ in pool]
    if next(box.orders(catalog, builds), None) is None:
        raise ValueError("The shortlisted CSV specimens contain no legal trio")
    inventory = {build.species_id: (index, source) for _, build, index, source in pool}

    local, log_report = [], None
    if log is not None:
        sets = battle_log.parse_log(private_path(log).read_text(encoding="utf-8"))
        local, log_report = battle_log.export_meta(sets, battle_log.SpeciesNames(catalog), catalog, fmt)
        if allowed is not None:
            before = sum(row["weight"] for row in local)
            def cup_member(member):
                sid = member["species_id"]
                return sid in allowed and modeled_stats(
                    catalog.species[sid], parse_build(catalog, member),
                    projections.cpms, rules).level <= cup.max_level

            local = [row for row in local if all(cup_member(member) for member in row["team"])]
            log_report["excluded_outside_cup"] = before - sum(row["weight"] for row in local)
        log_report["used_battles"] = sum(row["weight"] for row in local)

    with TemporaryDirectory(prefix="countercurrent-recommend-") as temporary:
        root = Path(temporary)
        box_path, panel_path = root / "box.json", root / "panel.json"
        box_path.write_text(json.dumps({rules["league"]: [build.json() for build in builds]}))
        panel_path.write_text(json.dumps(blend_panel(box.load_sample(panel), local)))
        arguments = SimpleNamespace(format=fmt, cup=Path(cup.path) if cup else None,
                                    box=box_path, meta=panel_path, mode="box", add=None, top=3)
        with ExperimentCache(root / "bench.sqlite3") as cache:
            screen = box.run(arguments, cache)
    teams = recovery_rank(box_query.saved_rows(screen), catalog)
    for row in teams:
        for member in row["team"]:
            member["scan_index"], member["move_basis"] = inventory[member["species_id"]]
    return dict(format=fmt, cup=cup.cup_id if cup else None, policy=screen["policy"],
                baseline=baseline.name, historical_panel=panel.name, local_meta=log_report,
                historical_share=0.5 if local else 1.0, modeled_opponents=screen["opponents"],
                weighted_panel_size=screen["weight"], lead_loss_rule=screen["lead_loss_rule"],
                eligible_owned_forms=eligible_forms, shortlisted_forms=len(pool), excluded=excluded,
                hole_fillers_added=hole_fillers,
                tested_orders=screen["baseline_orders"], teams=teams,
                scope="Fixed-policy screen; saved kits require in-game verification.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, help="local Poké Genie CSV")
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--league", choices=tuple(box.FORMATS))
    target.add_argument("--cup", help="bundled cup ID or CupSpec JSON path")
    parser.add_argument("--baseline", type=Path, help="saved Box report used to shortlist forms")
    parser.add_argument("--panel", type=Path, help="historical ordered-team panel JSON or CSV")
    parser.add_argument("--battle-log", type=Path, help="local shorthand log for the selected format")
    parser.add_argument("--pool-size", type=int, default=5, help="maximum owned forms to evaluate")
    parser.add_argument("--interactive", action="store_true", help="prompt for missing input and format")
    args = parser.parse_args(argv)
    try:
        if args.interactive:
            args.input = args.input or Path(input("Poké Genie CSV path: ").strip())
            if not (args.league or args.cup):
                label = input("League or cup ID: ").strip()
                if label in box.FORMATS:
                    args.league = label
                else:
                    args.cup = label
            if args.battle_log is None:
                value = input("Local battle log path (optional): ").strip()
                if value:
                    args.battle_log = Path(value)
        if not args.input or not (args.league or args.cup):
            parser.error("Supply --input and --league or --cup, or use --interactive")
        if args.pool_size < 3:
            parser.error("--pool-size must be at least 3")
        cup = _load_cup(args.cup) if args.cup else None
        fmt = args.league or (cup.league + ("-mega" if cup.allow_megas else ""))
        if fmt not in box.FORMATS:
            raise ValueError(f"Unsupported Box format {fmt}")
        result = recommend(args.input, fmt, cup=cup, baseline=args.baseline,
                           panel=args.panel, log=args.battle_log, limit=args.pool_size)
    except (EOFError, OSError, ValueError, csv.Error, SpecialMechanicRequired) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()

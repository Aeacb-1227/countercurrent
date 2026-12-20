"""Generate Pokémon GO storage queries from Countercurrent reports or target lists."""

import argparse
from collections import defaultdict
import json
from pathlib import Path

from .catalog import Catalog
from .cup_config import eligible_species, load_cup
from .rulesets import MEGA_RULESETS, RULESETS


ROOT = Path(__file__).resolve().parents[1]
BOX_EXAMPLES = ROOT / "examples" / "box"
LEAGUE_CAPS = {"little": 500, "great": 1500, "ultra": 2500, "master": None}
LEAGUES = (*LEAGUE_CAPS, "great-mega", "ultra-mega", "master-mega")
REPORT_ROWS = {
    "baseline": "team",
    "results": "team",
    "best_teams": "order",
    "final_ranking": "config",
}


def report_targets(report, *, top=None):
    """Read the ranked teams from a Box, experiment, cup, or two-stage report."""
    if not isinstance(report, dict):
        raise ValueError("Expected a saved Countercurrent report object")
    field = next((name for name in REPORT_ROWS if name in report), None)
    if field is None:
        raise ValueError("No recognized ranked team section in report")
    rows = report[field]
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"Report section {field} has no ranked teams")
    targets = []
    for rank, row in enumerate(rows[:top], 1):
        members = row.get(REPORT_ROWS[field]) if isinstance(row, dict) else None
        if field == "final_ranking" and isinstance(members, str):
            parts = [slot.rpartition(":") for slot in members.split("|")]
            if len(parts) != 3 or any(not separator or not index.isascii() or not index.isdecimal()
                                      for _, separator, index in parts):
                raise ValueError(f"Invalid configuration in {field} at rank {rank}")
            members = [sid for sid, _, _ in parts]
        if not isinstance(members, list) or len(members) != 3:
            raise ValueError(f"Invalid team in {field} at rank {rank}")
        for member in members:
            species = member.get("species_id") if isinstance(member, dict) else member
            if not isinstance(species, str) or not species.strip():
                raise ValueError(f"Missing species ID in {field} at rank {rank}")
            targets.append(species)
    return tuple(dict.fromkeys(targets))


def resolve_targets(catalog, targets):
    """Resolve catalog IDs, exact display names, or Pokédex numbers."""
    names = defaultdict(list)
    by_dex = defaultdict(list)
    for sid, record in catalog.species.items():
        names[record["speciesName"].casefold()].append(sid)
        by_dex[record["dex"]].append(sid)

    resolved = {}
    for value in targets:
        name = value.strip().casefold()
        if name in catalog.species:
            matches = [name]
        elif name.isascii() and name.isdecimal():
            matches = by_dex.get(int(name), ())
        else:
            matches = names.get(name, ())
        if not matches:
            raise ValueError(f"Unknown species {value!r}")
        if len({catalog.species[sid]["dex"] for sid in matches}) > 1:
            raise ValueError(f"Ambiguous species {value!r}. Use a catalog species ID.")
        resolved.update(dict.fromkeys(matches))
    return tuple(resolved)


def family_dex_numbers(catalog, species_ids):
    """Expand all connected evolution lines, including catalog form aliases."""
    adjacent = defaultdict(set)
    family_roots = {}
    for sid, record in catalog.species.items():
        dex = record["dex"]
        family = record.get("family") or {}
        relatives = [family.get("parent"), *family.get("evolutions", ())]
        for relative in relatives:
            if relative in catalog.species:
                other = catalog.species[relative]["dex"]
                adjacent[dex].add(other)
                adjacent[other].add(dex)
        if family_id := family.get("id"):
            root = family_roots.setdefault(family_id, dex)
            adjacent[dex].add(root)
            adjacent[root].add(dex)

    included = {catalog.species[sid]["dex"] for sid in species_ids}
    pending = list(included)
    while pending:
        additions = adjacent[pending.pop()] - included
        included.update(additions)
        pending.extend(additions)
    return tuple(sorted(included))


def _report_league(report):
    ruleset = report.get("ruleset")
    if isinstance(ruleset, dict):
        ruleset = ruleset.get("ruleset_id")
    if isinstance(ruleset, str) and ruleset in RULESETS:
        league, _ = RULESETS[ruleset]
        return league + "-mega" if ruleset in MEGA_RULESETS else league
    cup = report.get("cup")
    if isinstance(cup, dict) and cup.get("league") in LEAGUE_CAPS:
        return cup["league"] + "-mega" if cup.get("allow_megas") else cup["league"]
    label = report.get("format")
    return label if label in LEAGUES else None


def _load_cup(value):
    path = Path(value)
    if path.is_file():
        return load_cup(path)
    if path.name == value and not path.suffix:
        for folder in (ROOT / "data" / "cups", BOX_EXAMPLES / "cups"):
            candidate = folder / f"{value}.json"
            if candidate.is_file():
                return load_cup(candidate)
    raise ValueError(f"Unknown cup or unreadable cup file {value!r}")


def search_queries(dex_numbers, *, mode, league=None, cp_cap=None, max_length=1000,
                   days=None, iv_screen=False):
    """Pack each query independently, repeating its filters on every line."""
    filters = []
    if mode == "keepers" and (league is None or not league.endswith("-mega")):
        cap = cp_cap if cp_cap is not None else LEAGUE_CAPS.get(league)
        if cap is not None:
            filters.append(f"cp-{cap}")
    if iv_screen:
        filters.extend(("4*",) if league.startswith("master") else
                       ("0-1attack", "3-4defense", "3-4hp"))
    if mode == "catches" and days is not None:
        filters.append(f"age0-{days}" if days else "age0")

    suffix = "".join(f"&{term}" for term in filters)
    query = ""
    results = []
    for dex in sorted(set(dex_numbers)):
        token = str(dex)
        if len(token) + len(suffix) > max_length:
            raise ValueError("Maximum query length is too small for the selected filters")
        combined = f"{query},{token}" if query else token
        if len(combined) + len(suffix) > max_length:
            results.append(query + suffix)
            combined = token
        query = combined
    if not query:
        raise ValueError("No species match the requested targets")
    results.append(query + suffix)
    return tuple(results)


def _read_report(path):
    report = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(report, dict):
        raise ValueError("Expected a saved Countercurrent report object")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, help="saved Countercurrent JSON report")
    parser.add_argument("--league", choices=LEAGUES)
    parser.add_argument("--cup", help="bundled cup ID or path to a CupSpec JSON file")
    parser.add_argument("--species", nargs="+", action="extend", default=[],
                        help="catalog IDs, quoted display names, or Pokédex numbers")
    parser.add_argument("--mode", choices=("keepers", "hunt", "catches"), default="keepers")
    parser.add_argument("--top", type=int, help="use this many ranked teams")
    parser.add_argument("--days", type=int, help="maximum catch age in days, in catches mode")
    parser.add_argument("--iv-screen", action="store_true", help="apply a broad IV screen in keepers mode")
    parser.add_argument("--max-length", type=int, default=1000, help="maximum characters per query")
    args = parser.parse_args(argv)
    if args.max_length < 1 or (args.top is not None and args.top < 1):
        parser.error("--max-length and --top must be positive")
    if args.days is not None and (args.days < 0 or args.mode != "catches"):
        parser.error("--days must be nonnegative and requires --mode catches")
    if args.iv_screen and args.mode != "keepers":
        parser.error("--iv-screen requires --mode keepers")

    try:
        report_path = args.report
        if report_path is None and not (args.species or args.cup) and args.league:
            bundled = BOX_EXAMPLES / "meta" / f"{args.league}.json"
            if bundled.is_file():
                report_path = bundled
        if args.top is not None and report_path is None:
            raise ValueError("--top requires a saved or bundled report")
        if report_path is None and not (args.species or args.cup):
            raise ValueError("Supply --report, --cup, --species, or a league with a bundled report")

        report = _read_report(report_path) if report_path else {}
        cup = _load_cup(args.cup) if args.cup else None
        reported_cup = report.get("cup")
        cap = reported_cup.get("cp_cap") if isinstance(reported_cup, dict) else None
        if cap is not None and (type(cap) is not int or cap < 10):
            raise ValueError("Invalid CP cap in saved cup report")
        if isinstance(reported_cup, dict):
            reported_cup = reported_cup.get("cup_id")
        if cup and ((reported_cup and cup.cup_id != reported_cup) or
                    (cap is not None and cup.cp_cap != cap)):
            raise ValueError("--cup disagrees with the saved report's cup")
        cup_league = (cup.league + ("-mega" if cup.allow_megas else "")) if cup else None
        leagues = {value for value in (args.league, cup_league, _report_league(report)) if value}
        if len(leagues) > 1:
            raise ValueError("League, cup, and report formats disagree")
        league = next(iter(leagues), None)
        if args.iv_screen and not league:
            raise ValueError("--iv-screen requires a league or cup")

        catalog = Catalog.pinned(season=report.get("season"))
        targets = [species for value in args.species for species in value.split(",")]
        if report_path:
            targets.extend(report_targets(report, top=args.top))
        species_ids = resolve_targets(catalog, targets)
        if cup:
            eligible, _ = eligible_species(catalog, cup)
            allowed = {record["speciesId"] for record in eligible}
            species_ids = tuple(sid for sid in species_ids if sid in allowed) if targets else tuple(allowed)
        queries = search_queries(
            family_dex_numbers(catalog, species_ids), mode=args.mode, league=league,
            cp_cap=cup.cp_cap if cup else cap, max_length=args.max_length,
            days=args.days, iv_screen=args.iv_screen,
        )
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print("\n".join(queries))


if __name__ == "__main__":
    main()

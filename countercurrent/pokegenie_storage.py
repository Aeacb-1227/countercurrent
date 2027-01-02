"""Offline Poké Genie import and exact storage build projections."""
from __future__ import annotations

import csv
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from functools import cache
from pathlib import Path
import re
import subprocess
import unicodedata

from .catalog import battle_stats, best_legal_level, check_ivs, load_reference_cpm
from .iv_analysis import iv_options, relative_stat_product

LEAGUES = {"Great League": 1500, "Ultra League": 2500, "Master League": None}
MASTER_CAP = 100_000  # Above every CPM-table build, including Megas.
REQUIRED = {
    "Index", "Name", "Pokemon", "CP", "HP", "Atk IV", "Def IV", "Sta IV",
    "Level Min", "Level Max",
}
GENDER_EVOLUTIONS = {
    "froslass": "female", "vespiquen": "female", "salazzle": "female",
    "gallade": "male", "mothim": "male", "wormadam": "female",
    "basculegion_male": "male", "basculegion_female": "female",
    "meowstic": "male", "meowstic_female": "female",
    "oinkologne": "male", "oinkologne_female": "female",
}


GENDERED_EVOLUTION_PAIRS = {
    "espurr": ("meowstic", "meowstic_female"),
    "lechonk": ("oinkologne", "oinkologne_female"),
}
SEX_NAMED_FORMS = {"meowstic", "oinkologne", "indeedee", "basculegion", "nidoran"}
STATUS_PREFIX = re.compile(r"^(Shadow|Purified)\b[\s:()-]*", re.I)
STATUS_SUFFIX = re.compile(r"(?:^|\s+|\s*\(\s*)(Shadow|Purified)\s*\)?$", re.I)
DEFAULT_FORMS = {"normal", "default", "standard", "roaming", "chest"}
FORM_ALIASES = {
    "alolan": {"alola"}, "galarian": {"galar"}, "hisuian": {"hisui"},
    "paldean": {"paldea"}, "hero": {"hero of many battles"},
    "aqua": {"aqua breed", "paldean aqua", "paldean aqua breed"},
    "blaze": {"blaze breed", "paldean blaze", "paldean blaze breed"},
    "combat": {"combat breed", "paldean combat", "paldean combat breed"},
    "zen": {"zen mode"}, "galarian zen": {"galarian zen mode", "galar zen"},
    "core": {"minior core"}, "meteor": {"minior meteor"},
    "shield": {"shield forme", "shield form"}, "blade": {"blade forme", "blade form"},
    "midday": {"midday form"}, "midnight": {"midnight form"}, "dusk": {"dusk form"},
    "plant": {"plant cloak"}, "sandy": {"sandy cloak"}, "trash": {"trash cloak"},
    "average": {"average size"}, "small": {"small size"}, "large": {"large size"},
    "super": {"super size"}, "altered": {"altered forme"}, "origin": {"origin forme"},
    "attack": {"attack forme"}, "defense": {"defense forme"}, "speed": {"speed forme"},
    "incarnate": {"incarnate forme"}, "therian": {"therian forme"},
    "ordinary": {"ordinary form"}, "resolute": {"resolute form"},
    "aria": {"aria forme"}, "pirouette": {"pirouette forme"},
    "baile": {"baile style"}, "pom-pom": {"pom pom", "pompom", "pom-pom style"},
    "pau": {"pau style"}, "sensu": {"sensu style"},
    "red": {"red stripe"}, "blue": {"blue stripe"}, "white": {"white stripe"},
    "full belly": {"full_belly", "fullbelly"}, "hangry": {"hangry mode"},
    "male": {"♂"}, "female": {"♀"},
}


def scan_gender(scan):
    return {"m": "male", "male": "male", "♂": "male", "f": "female",
            "female": "female", "♀": "female"}.get(scan.raw.get("Gender", "").casefold())


def normalized(text):
    return "".join(c for c in unicodedata.normalize("NFKD", text).casefold() if c.isalnum())


def split_status(label):
    """Extract explicit status affixes without treating a form as a status."""
    statuses = set()
    while match := STATUS_PREFIX.search(label) or STATUS_SUFFIX.search(label):
        statuses.add(match.group(1).casefold())
        label = (label[:match.start()] + label[match.end():]).strip()
    return label, statuses


def form_keys(qualifier):
    words = re.sub(r"\s+form(?:e)?$", "", qualifier.strip().casefold())
    aliases = {qualifier, words, *FORM_ALIASES.get(words, ())}
    if words in DEFAULT_FORMS:
        aliases.update(DEFAULT_FORMS)
    return {normalized(alias) for alias in aliases}


def catalog_identity(record):
    """Return the base display name, exact form labels, and optional sex."""
    label, _ = split_status(record["speciesName"])
    base, _, tail = label.partition(" (")
    qualifier = tail.rstrip(")").replace(") (", " ")
    sid = re.sub(r"_(?:shadow|purified)$", "", record["speciesId"])
    model = re.sub(r"_(?:male|female)$", "", sid)
    sex = None
    if model in SEX_NAMED_FORMS:
        sex = "female" if sid.endswith("_female") else "male"
        # Nidoran uses a non-parenthesized suffix in the catalog.
        if model == "nidoran":
            base, qualifier = "Nidoran", sex
    keys = form_keys(qualifier)
    if sex:
        keys.add(sex)
    if not qualifier:
        keys.update(DEFAULT_FORMS)
    return normalized(base), keys, sex, not qualifier


@dataclass(frozen=True)
class Scan:
    index: str
    raw: dict
    dex: int
    ivs: tuple[int, int, int]
    cp: int
    hp: int
    levels: tuple[float, ...]

    def rank_percent(self, league):
        suffix = {"Great League": "G", "Ultra League": "U", "Little League": "L"}.get(league)
        return self.league_percent("Rank %", suffix)

    def league_percent(self, field, suffix):
        value = self.raw.get(f"{field} ({suffix})", "").strip()
        if field == "Stat Product" and not value.endswith("%"):
            return None
        if not value:
            return None
        try:
            pct = Decimal(value.removesuffix("%").strip())
        except InvalidOperation:
            return None
        return pct if pct.is_finite() and 0 <= pct <= 100 else None

    @property
    def exported_s_rank_leagues(self):
        ranks = set()
        for league, name in (("G", "Great League"), ("U", "Ultra League"), ("L", "Little League")):
            if (self.rank_percent(name) or 0) >= Decimal("99.5"):
                ranks.add(name)
            if (self.league_percent("Stat Product", league) or 0) >= Decimal("99.5"):
                ranks.add(name)
        return frozenset(ranks)

    @property
    def exported_s_rank(self):
        return bool(self.exported_s_rank_leagues)

    @property
    def absolute_keep(self):
        return self.ivs in ((0, 0, 0), (15, 15, 15))


def read_scans(stream):
    reader = csv.DictReader(stream, strict=True)
    reader.fieldnames = [name.strip().lstrip("\ufeff").strip() for name in reader.fieldnames or ()]
    missing = REQUIRED - set(reader.fieldnames)
    if missing:
        raise ValueError(f"Invalid Poké Genie headers. Missing: {', '.join(sorted(missing))}")
    if "" in reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
        raise ValueError("Invalid Poké Genie headers: blank or duplicate names")
    seen = set()
    for row in reader:
        if None in row or None in row.values():
            raise ValueError(f"Inconsistent column count on line {reader.line_num}")
        row = {key: value.strip() for key, value in row.items()}
        try:
            index = row["Index"]
            if not index or index in seen:
                raise ValueError("empty or duplicate Index")
            ivs = tuple(int(row[name]) for name in ("Atk IV", "Def IV", "Sta IV"))
            check_ivs(ivs)
            lo, hi = (float(row[name]) * 2 for name in ("Level Min", "Level Max"))
            if not (2 <= lo <= hi <= 102 and lo.is_integer() and hi.is_integer()):
                raise ValueError("invalid half-level range")
            dex, cp, hp = int(row["Pokemon"]), int(row["CP"]), int(row["HP"])
            if dex <= 0 or min(cp, hp) < 10 or not row["Name"]:
                raise ValueError("invalid specimen identity, CP or HP")
        except ValueError as exc:
            raise ValueError(f"Invalid scan on line {reader.line_num}: {exc}") from exc
        seen.add(index)
        yield Scan(index, row, dex, ivs, cp, hp,
                   tuple(step / 2 for step in range(int(lo), int(hi) + 1)))


def private_path(path, *, checkout=None):
    checkout = checkout or Path(__file__).resolve().parents[1]
    resolved = Path(path).expanduser().resolve()
    if resolved.is_relative_to(checkout.resolve()):
        raise ValueError("Collection inputs and outputs must be outside the checkout")
    # Reject tracked locations even in another checkout. Ignored paths in a
    # separate private checkout and standalone directories are allowed.
    existing_parent = next(parent for parent in resolved.parents if parent.is_dir())
    git_root = subprocess.run(
        ["git", "-C", str(existing_parent), "rev-parse", "--show-toplevel"],
        capture_output=True, text=True, check=False,
    )
    if git_root.returncode == 0:
        root = Path(git_root.stdout.strip()).resolve()
        review = subprocess.run(
            ["git", "-C", str(root), "check-ignore", "-q", "--",
             str(resolved.relative_to(root))], capture_output=True, check=False,
        )
        if review.returncode != 0:
            raise ValueError("Collection paths inside another checkout must be gitignored")
    return resolved


class Projections:
    def __init__(self, catalog):
        self.catalog = catalog
        self.cpms = load_reference_cpm()
        self.by_dex = defaultdict(list)
        self.megas = defaultdict(list)
        for sid, record in catalog.species.items():
            self.by_dex[record["dex"]].append(sid)
            if "mega" in record.get("tags", ()):
                stem = re.split(r"_(?:mega|primal)", sid, maxsplit=1)[0]
                if sid.endswith("_purified"):
                    stem += "_purified"
                self.megas[stem].append(sid)

    def identify(self, scan):
        raw_status = scan.raw.get("Shadow/Purified", "").strip()
        status = normalized(raw_status)
        if status in {"", "normal", "no", "none", "0", "false", "na"}:
            status = ""
        status = {"1": "shadow", "2": "purified"}.get(status, status)
        if status not in {"", "shadow", "purified"}:
            return None

        name, named_status = split_status(scan.raw["Name"])
        form, form_status = split_status(scan.raw.get("Form", ""))
        explicit = named_status | form_status
        if len(explicit) > 1 or (explicit and raw_status and status not in explicit):
            return None
        if explicit:
            status = explicit.pop()

        name_key = normalized(name.replace("♂", " Male").replace("♀", " Female"))
        form = form.replace("♂", "Male").replace("♀", "Female")
        form_key = normalized(re.sub(r"\s+form(?:e)?$", "", form, flags=re.I))
        gender = scan_gender(scan)
        matches = []
        for sid in self.by_dex.get(scan.dex, ()):
            record = self.catalog.species[sid]
            tags = record.get("tags", ())
            record_status = next((tag for tag in ("shadow", "purified") if tag in tags), "")
            if record_status != status:
                continue
            base, keys, sex, unqualified = catalog_identity(record)
            if sex and gender and gender != sex:
                continue
            if form_key and form_key not in keys and not (sex and form_key in DEFAULT_FORMS):
                continue
            named_forms = {qualified for key in keys - {""}
                           for form_label in (key, key + "form", key + "forme")
                           for qualified in (base + form_label, form_label + base)}
            if "megax" in keys or "megay" in keys:
                named_forms.update("mega" + base + variant[-1]
                                   for variant in keys & {"megax", "megay"})
            if name_key in named_forms or (name_key == base and
                    (form_key or unqualified or (sex and (gender or base == "nidoran"))
                     or keys & DEFAULT_FORMS)):
                matches.append(sid)
        return matches[0] if len(matches) == 1 else None

    @cache
    def reachable(self, sid, gender, ivs):
        targets = {sid}
        missing = set()
        pending = [sid]
        while pending:
            parent = pending.pop()
            record = self.catalog.species[parent]
            family = record.get("family") or {}
            children = family.get("evolutions", ())
            children = GENDERED_EVOLUTION_PAIRS.get(parent, children)
            for child in (*children, *self.megas[parent]):
                stem = re.sub(r"_(?:shadow|purified)$", "", child)
                required = GENDER_EVOLUTIONS.get(stem, GENDER_EVOLUTIONS.get(stem.split("_")[0]))
                if required and gender and gender != required:
                    continue
                if required and not gender:
                    missing.add(f"gender needed for {child}")
                if parent == "tyrogue":
                    highest = max(ivs)
                    options = ("hitmonlee", "hitmonchan", "hitmontop")
                    if stem in options and ivs[options.index(stem)] != highest:
                        continue
                if child not in self.catalog.species:
                    # Known spelling in the pin, resolved to the exact catalog ID below.
                    child = {"lycranroc_dusk": "lycanroc_dusk"}.get(child, child)
                if child not in self.catalog.species:
                    missing.add(f"source evolution missing: {child}")
                elif child not in targets:
                    targets.add(child)
                    pending.append(child)
        return tuple(sorted(targets)), tuple(sorted(missing))

    @cache
    def reference(self, sid, league, maximum):
        record = self.catalog.species[sid]
        cap = LEAGUES.get(league, 500)
        if cap is None:
            return battle_stats(record, (15, 15, 15), maximum, self.cpms)
        return iv_options(record, self.cpms, cp_cap=cap, max_level=maximum,
                          top_n=1).top_stat_product

    @cache
    def best(self, sid, ivs, league, maximum, minimum):
        species = self.catalog.species[sid]
        floor = max(minimum, species.get("levelFloor", 1))
        if floor > maximum:
            return None
        return best_legal_level(species, ivs, self.cpms,
                                cp_cap=LEAGUES.get(league, 500) or MASTER_CAP,
                                min_level=floor, max_level=maximum)

    def project(self, scan, *, leagues=(*LEAGUES, "Little League"), include_stat_product=True):
        sid = self.identify(scan)
        if sid is None:
            return None, (), (), ("unresolved scanned species/form",)
        species = self.catalog.species[sid]
        levels = tuple(level for level in scan.levels
                       if (stats := battle_stats(species, scan.ivs, level, self.cpms)).cp == scan.cp
                       and stats.hp == scan.hp)
        issues = []
        if not levels:
            issues.append("scan CP and HP do not reconcile with its level range")
            levels = scan.levels
        gender = scan_gender(scan)
        targets, uncertain = self.reachable(sid, gender, scan.ivs)
        builds = []
        for target in targets:
            for league in leagues:
                for maximum in (50, 51):
                    outcomes = defaultdict(list)
                    for current in levels:
                        # A level-51 build is the explicit Best Buddy profile.
                        # Level 51 in a scan may itself include the reversible boost.
                        current_floor = min(current, 50)
                        outcome = self.best(target, scan.ivs, league, maximum, current_floor)
                        if maximum == 51 and outcome and outcome.level > 50:
                            if outcome.level < current_floor + 1:
                                outcome = self.best(target, scan.ivs, league, 50, current_floor)
                        outcomes[outcome].append(current)
                    if set(outcomes) == {None}:
                        builds.append({"species_id": target, "league": league, "max_level": maximum,
                                       "stats": None, "scan_levels": list(levels), "s_rank": False})
                        continue
                    reference = self.reference(target, league, maximum) if include_stat_product else None
                    for stats, current_levels in outcomes.items():
                        pct = relative_stat_product(stats, reference) if stats and reference else None
                        builds.append({"species_id": target, "league": league, "max_level": maximum,
                                       "stats": stats, "scan_levels": current_levels,
                                       "stat_product_pct": pct, "s_rank": pct is not None and pct >= 99.5})
        return sid, levels, tuple(builds), tuple(issues) + uncertain


def main(argv=None):
    import argparse
    from dataclasses import asdict
    from datetime import date
    import json
    import os
    from tempfile import NamedTemporaryFile

    from .catalog import Catalog
    from .experiment_cache import ExperimentCache
    from .storage_actions import (analyze, analyze_parallel, compact_decisions, existing_tags, grouped_decisions,
                                  search_groups, validate_batch_tag)
    from .storage_matchups import Matchups
    from .storage_panels import season29_panels

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Private Poké Genie CSV")
    parser.add_argument("--output", type=Path, required=True, help="Private report")
    parser.add_argument("--format", choices=("json", "compact", "grouped", "points"), default="json",
                        help="Full JSON report or copyable decisions")
    parser.add_argument("--point-config", type=Path, help="JSON opponents, usage weights and cutoffs for points")
    parser.add_argument("--workers", type=int, default=1, help="Processes for independent species groups")
    parser.add_argument("--cache", type=Path, help="Optional private SQLite matchup cache")
    parser.add_argument("--panels", type=Path, help="JSON list of dated exact opponent panels")
    parser.add_argument("--include-dynamic-opponents", action="store_true",
                        help="Include dynamic opponents in the default Season 29 panels")
    parser.add_argument("--custom-panels-only", action="store_true",
                        help="Use only the supplied panels instead of the default Season 29 panels")
    parser.add_argument("--ignore-master", action="store_true",
                        help="Skip Master matchups and tags")
    parser.add_argument("--tags", type=Path, help="Private JSON mapping CSV Index to existing league tags")
    parser.add_argument("--batch-tag", required=True, help="Existing in-game tag identifying exactly the export batch")
    parser.add_argument("--as-of", type=date.fromisoformat, required=True, help="Evidence cutoff (YYYY-MM-DD)")
    parser.add_argument("--season", default="daydream-destinations", choices=("pinned", "daydream-destinations"))
    args = parser.parse_args(argv)
    temporary = None
    disk_cache = None
    try:
        source, output = private_path(args.input), private_path(args.output)
        tag_path = private_path(args.tags) if args.tags else None
        point_path = args.point_config.resolve() if args.point_config else None
        inputs = (source, tag_path, point_path, args.panels.resolve() if args.panels else None)
        cache_path = private_path(args.cache) if args.cache else None
        if output in inputs or (cache_path is not None and cache_path in (*inputs, output)):
            raise ValueError("Output and cache paths must be distinct from inputs and each other")
        batch_tag = validate_batch_tag(args.batch_tag)
        with source.open(encoding="utf-8-sig", newline="") as stream:
            scans = list(read_scans(stream))
        tags = existing_tags(json.loads(tag_path.read_text()) if tag_path else {}, scans)
        if args.workers < 1:
            raise ValueError("Workers must be at least one")
        season = None if args.season == "pinned" else args.season
        catalog = Catalog.pinned(season=season)
        projections = Projections(catalog)
        specs = json.loads(args.panels.read_text()) if args.panels else []
        if not isinstance(specs, list):
            raise ValueError("Panels must be a JSON list")
        if args.season == "daydream-destinations" and not args.custom_panels_only:
            specs = season29_panels(projections, args.as_of,
                                    include_dynamic=args.include_dynamic_opponents) + specs
        if args.format == "points":
            from .storage_points import PointCheck

            if point_path is None:
                raise ValueError("--format points requires --point-config")
            if cache_path is not None:
                disk_cache = ExperimentCache(cache_path)
            matchups = Matchups(projections, specs, args.as_of, disk_cache=disk_cache,
                                excluded_leagues=("Master League",))
            result = PointCheck(matchups, json.loads(point_path.read_text(encoding="utf-8"))).report(scans)
            with NamedTemporaryFile(mode="w", encoding="utf-8", dir=output.parent,
                                    prefix=".storage-", delete=False) as stream:
                temporary = Path(stream.name)
                stream.write(result)
            os.replace(temporary, output)
            return
        excluded_leagues = ("Master League",) if args.ignore_master else ()
        if args.workers == 1:
            if cache_path is not None:
                disk_cache = ExperimentCache(cache_path)
            matchups = Matchups(projections, specs, args.as_of, disk_cache=disk_cache, excluded_leagues=excluded_leagues)
            rows = analyze(scans, projections, matchups, tags)
        else:
            matchups = Matchups(projections, specs, args.as_of, excluded_leagues=excluded_leagues)
            rows = analyze_parallel(scans, tags, workers=args.workers, season=season,
                                    specs=specs, as_of=args.as_of, cache_path=cache_path, excluded_leagues=excluded_leagues)
        profiles = {}
        for row in rows:
            builds = row.pop("builds")
            key = id(builds)
            if key not in profiles:
                profiles[key] = (str(len(profiles) + 1), builds)
            row["build_profile"] = profiles[key][0]
        report = {
            "schema_version": 2, "build_profiles": dict(profiles.values()), "as_of": args.as_of.isoformat(), "batch_tag": batch_tag,
            "catalog_timestamp": catalog.raw.get("timestamp"), "season": args.season,
            "excluded_leagues": excluded_leagues,
            "panel_provenance": [
                {"panel": p.name, "league": p.league, "source": p.source, "basis": p.basis,
                 "opponents": len(p.opponents),
                 "opponent_builds": [{"stats": asdict(stats), "fast_move": fast, "charged_moves": charges}
                                     for stats, fast, charges in p.opponents],
                 "observed_from": p.observed_from.isoformat(), "observed_through": p.observed_through.isoformat()}
                for p in matchups.panels],
            "assumptions": [
                "The input enumerates every Pokémon sharing the in-game batch tag, one physical copy per row.",
                "An omitted tag map means no input copy already has a league tag.",
                "Duel results apply to the dated panels and fixed policies in this report.",
                "Uncertain or protected copies can exceed the two selected slots.",
                "A late-season replay or cross-format opponent kit does not establish observed usage.",
            ],
            "rows": rows, "in_game_searches": search_groups(scans, rows, batch_tag),
        }
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=output.parent,
                                prefix=".storage-", delete=False) as stream:
            temporary = Path(stream.name)
            if args.format == "compact":
                summary, transfers, conditional = compact_decisions(rows)
                stream.write(f"{summary}\n\nTransfers\n{transfers}\n\nConditional keeps\n{conditional}\n")
            elif args.format == "grouped":
                stream.write(grouped_decisions(scans, rows))
            else:
                json.dump(report, stream, sort_keys=True, ensure_ascii=False,
                          allow_nan=False, separators=(",", ":"))
                stream.write("\n")
        os.replace(temporary, output)
    except (ValueError, KeyError, TypeError, OSError, csv.Error) as exc:
        parser.exit(2, f"Storage analysis failed: {exc}\n")
    finally:
        if disk_cache is not None:
            disk_cache.close()
        if temporary is not None:
            temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    # Use the canonical module for shared dataclasses when invoked by -m.
    from countercurrent.pokegenie_storage import main
    main()

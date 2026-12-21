"""Review GBL shorthand losses with explicit, repeatable battle hypotheses."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import cache
import json
from pathlib import Path
import re

from .battle_log import Battle, RATING, SET_HEADER, UNKNOWN, SpeciesNames, parse_log, slots
from .box_query import FORMATS, PRESETS
from .catalog import Catalog, load_reference_cpm
from .cup_config import eligible_species, load_cup
from .review_log_trends import PAGE_SIZE, page_trends, render_pages, write_csv
from .season_overlay import DAYDREAM_DESTINATIONS
from research_engine.battle_state_core import SpecialMechanicRequired


SECTION = re.compile(r"^={3,}\s*(.+?)\s*={3,}$")
DATES = re.compile(r"\s+\(([^()]*(?:\d)[^()]*)\)$")
SEASON = re.compile(r"^\s*(?:#+\s*|=+\s*|\[)?(?:GBL\s+)?Season\b", re.I)
SET = re.compile(r"^\s*(?:(?:-{2,}|#+)\s*)?(?:Rank\s+\d+\b|Ace\b|Veteran\b|Expert\b|Legend\b|Set\s+\d+\b)", re.I)
TEAM = re.compile(r"^Team(?:\s+change)?(?:\s*\((lead first)\))?(?:\s*:\s*|\s+[-–—]\s+)(.*?)$", re.I)
PREFIX = re.compile(r"^([WLT])\s*(?:[.):]|[–—-](?=\s))\s*", re.I)
OWN_POLICIES = ("revealed_matchup_protect", "bank_for_coverage_protect")
OPPONENT_POLICIES = ("revealed_matchup_protect", "protect_cheap")
SEEDS = (0, 1)


@dataclass(frozen=True)
class LoggedBattle:
    line: int
    league: str | None
    dates: str | None
    set_number: int
    set_header: str | None
    battle: Battle
    swap: str | None = None


def parse_review_log(source, *, initial_league=None):
    """Parse contextual sections without inferring a lead from team order."""
    league, dates = initial_league, None
    team = lead = swap = season = set_header = None
    set_number, set_has_battle = 1, False
    rows = []
    for number, raw in enumerate(source.splitlines(), 1):
        line = raw.strip().lstrip("\ufeff").strip()
        if not line:
            continue
        if SEASON.match(line):
            heading = line.strip("#=[] ")
            if season and heading != season and rows:
                raise ValueError(f"Line {number}: Review one season at a time")
            season = heading
            team = lead = swap = set_header = None
            league, dates = initial_league, None
            set_number, set_has_battle = 1, False
            continue
        if heading := SECTION.fullmatch(line):
            label = heading.group(1)
            date_match = DATES.search(label)
            dates = date_match.group(1) if date_match else None
            league = label[:date_match.start()] if date_match else label
            team = lead = swap = set_header = None
            set_number, set_has_battle = 1, False
            continue
        if RATING.fullmatch(line):
            if set_has_battle:
                set_number += 1
            set_header, set_has_battle, swap = None, False, None
            continue
        if SET_HEADER.fullmatch(line) or SET.match(line):
            if set_has_battle:
                set_number += 1
            set_header, set_has_battle, swap = line, False, None
            continue
        if match := TEAM.fullmatch(line):
            lead_first, value = match.groups()
            replacement = re.split(r"\s*(?:->|→)\s*", value)
            if len(replacement) == 2 and team and replacement[0] in team and replacement[1]:
                new_team = tuple(replacement[1] if label == replacement[0] else label for label in team)
            elif value.casefold() in UNKNOWN:
                new_team = None
            else:
                new_team = slots(value)
                if len(new_team) != 3 or any(slot.casefold() in UNKNOWN for slot in new_team):
                    raise ValueError(f"Line {number}: Team requires three named members or a known X -> Y swap")
            team, lead = new_team, new_team[0] if lead_first and new_team else None
            swap = None
            continue
        if line.casefold().startswith("swap:"):
            swap = line.partition(":")[2].strip()
            if swap.casefold() in UNKNOWN:
                swap = None
            continue
        if line.casefold().startswith("lead:"):
            lead = line.partition(":")[2].strip()
            if lead.casefold() in UNKNOWN:
                lead = None
            continue
        line = re.sub(r"^[-*•]\s+", "", line) if line not in {"- W", "- L", "- T"} else line
        line = PREFIX.sub(lambda match: match.group(1).upper() + ": ", line)
        if line.strip() in {"W:", "L:", "T:"}:
            line = line[0]
        # Written notes may use a spaced dash after an outcome-first lineup.
        if re.match(r"^[WLT](?:\s|:)", line):
            line = re.sub(r"\s+[–—]\s+", " # ", line, count=1)
        try:
            parsed = parse_log(line, team=team, lead=lead)
        except ValueError as exc:
            raise ValueError(f"Line {number}: {exc}") from exc
        if parsed and parsed[0].battles:
            rows.append(LoggedBattle(number, league, dates, set_number, set_header, parsed[0].battles[0], swap))
            swap = None
            set_has_battle = True
    return season, rows


def key(text):
    return " ".join(re.findall(r"[a-z0-9]+", (text or "").casefold()))


class Matchups:
    def __init__(self, catalog, overrides=()):
        from .experiments import parse_build

        self.catalog = catalog
        self.names = SpeciesNames(catalog)
        self.cpms = load_reference_cpm()
        self.overrides = {}
        for raw in overrides:
            build = parse_build(catalog, raw)
            if build.species_id in self.overrides:
                raise ValueError(f"Duplicate supplied build for {build.species_id}")
            self.overrides[build.species_id] = build
        # Reuse matchups within one review without retaining completed reviews.
        self.scope = cache(self.scope)
        self.build = cache(self.build)
        self.cells = cache(self.cells)
        self.formats = {}
        shorthand = {"great": "GL", "ultra": "UL", "master": "ML", "little": "LC"}
        for fmt in FORMATS:
            league, _, edition = fmt.partition("-")
            alias = [fmt, league + " league", "open " + league + " league", shorthand[league]] if not edition else [
                fmt, f"mega {league} league", f"{league} league mega edition",
                f"{league} league mega", f"mega {league}", f"{league} mega edition"]
            if fmt == "little":
                alias.append("little cup")
            for label in alias:
                self.formats[key(label)] = (fmt, None)
        for name, path in PRESETS.items():
            cup = load_cup(path)
            fmt = cup.league + ("-mega" if cup.allow_megas else "")
            for label in (name, name + " cup", name + " cup GL", cup.title):
                self.formats[key(label)] = (fmt, name)
        if "championship" in PRESETS:
            for label in ("2027 GO EUIC Cup", "GO Championship Series Cup", "GO Championships Series Cup",
                          "2027 GO Championship Series Cup", "2027 GO Championships Series Cup"):
                self.formats[key(label)] = self.formats["championship"]

    def format(self, label):
        return self.formats.get(key(label))

    def scope(self, fmt, preset):
        from .box import reference_kits
        from .rulesets import ruleset_preflight

        rules = ruleset_preflight({"format_id": fmt, "ruleset_id": FORMATS[fmt]}, catalog=self.catalog)
        kits = reference_kits(rules["league"])
        allowed = None
        limit = rules["maximum_level"]
        if preset:
            cup = load_cup(PRESETS[preset])
            allowed = {p["speciesId"] for p in eligible_species(self.catalog, cup)[0]}
            limit = cup.max_level
            extra = PRESETS[preset].parent.parent / (preset + "-kits.json")
            if extra.is_file():
                kits.update({row["species_id"]: row for row in json.loads(extra.read_text())})
        return rules, kits, allowed, limit

    def build(self, fmt, preset, sid, own):
        from .experiments import modeled_stats, parse_build
        from .rulesets import require_format_forms, require_released

        rules, kits, allowed, limit = self.scope(fmt, preset)
        if allowed is not None and sid not in allowed:
            raise ValueError(f"{sid} is outside {preset} eligibility")
        require_released(self.catalog, [sid], rules["eligibility_mode"], context="Log review")
        require_format_forms(self.catalog, [sid], rules, context="Log review")
        build = self.overrides.get(sid) if own else None
        source = "supplied build"
        if build is None and sid in kits:
            build = parse_build(self.catalog, kits[sid])
            source = "reference kit"
        if build is None:
            options = self.catalog.move_sets(sid)
            if not options:
                raise ValueError(f"No modeled moveset for {sid}")
            kit = options[0]
            build = parse_build(self.catalog, {"species_id": sid, "fast_move": kit.fast_move,
                                               "charged_moves": list(kit.charged_moves)})
            source = "first catalog kit"
        stats = modeled_stats(self.catalog.species[sid], build, self.cpms, rules, opponent=not own)
        if stats.level > limit:
            raise ValueError(f"{sid} level is above the scenario limit")
        return build, {**build.json(), "kit_source": source, "modeled_level": stats.level,
                       "modeled_ivs": list(stats.ivs), "modeled_cp": stats.cp}

    def cells(self, scope, own, foe):
        from .experiments import BATTLE_CMP_TIE, battle_cell

        rules = self.scope(*scope)[0]
        cells = []
        for policy in OWN_POLICIES:
            for opponent in OPPONENT_POLICIES:
                for seed in SEEDS:
                    cell = battle_cell(self.catalog, own, foe, policy, opponent, seed,
                                       BATTLE_CMP_TIE, 900, self.cpms, ruleset=rules)
                    first_swap = next((event for event in cell.get("events", ())
                                       if event.startswith(("a:swap:", "a:post_charge_swap:"))), None)
                    target = own[int(first_swap.split(":")[2])].species_id if first_swap else None
                    cells.append(dict(policy=policy, opponent_policy=opponent, seed=seed,
                                      utility=cell["utility"], reason=cell["reason"], turns=cell.get("turns"),
                                      first_swap=target))
        return cells

    def simulate(self, logged, own, foe, lead):
        from .experiments import parse_team

        scope = self.format(logged.league)
        if scope is None:
            raise ValueError("Unknown league or unsupported cup rules")
        a = [self.build(*scope, sid, True) for sid in own]
        b = [self.build(*scope, sid, False) for sid in foe]
        original = parse_team(self.catalog, [build.json() for build, _ in a])
        opponent = parse_team(self.catalog, [build.json() for build, _ in b])
        orders = [lead] if lead else list(own)
        results = []
        for sid in orders:
            order = (sid, *(other for other in own if other != sid))
            builds = tuple(original[own.index(member)] for member in order)
            results.append(dict(order=order, cells=self.cells(scope, builds, opponent)))
        return dict(lead_recorded=bool(lead), own_builds=[profile for _, profile in a],
                    opponent_builds=[profile for _, profile in b], scenarios=results)


def assessment(simulation):
    """A stable practice line needs the same policy to win every reply/seed."""
    scenarios = simulation["scenarios"]
    cells = [cell for scenario in scenarios for cell in scenario["cells"]]
    if not any(cell["utility"] is not None for cell in cells):
        return "unresolved", None
    for scenario in scenarios:
        for policy in OWN_POLICIES:
            sample = [cell for cell in scenario["cells"] if cell["policy"] == policy]
            if len(sample) == len(OPPONENT_POLICIES) * len(SEEDS) and all(
                    cell["utility"] == 1 for cell in sample):
                status = "hidden_winnable" if simulation["lead_recorded"] else "lead_to_test"
                return status, dict(lead=scenario["order"][0], policy=policy, wins=len(sample),
                                    first_swap=sample[0]["first_swap"])
    if any(cell["utility"] == 1 for cell in cells):
        return "conditional_win", None
    return "no_win_found", None


def archetypes(matchups, own, foe):
    if not all(own) or not foe[0]:
        return []
    tags = [("opponent_lead", foe[0])]
    if foe[1] and foe[2]:
        left, right = (set(matchups.catalog.species[sid]["types"]) - {"none"} for sid in foe[1:])
        tags.extend(("shared_backline_type", typ) for typ in sorted(left & right))
    return tags


def review(season, entries, matchups, *, battle_offset=0):
    entries = tuple(entries)
    totals = Counter()
    patterns = defaultdict(Counter)
    losses = []
    names = matchups.names
    for row in entries:
        battle = row.battle
        totals[battle.result] += 1
        own = tuple(names.resolve(n) for n in battle.team or ())
        foe = tuple(names.resolve(n) if n else None for n in battle.opponents)
        scope = matchups.format(row.league)
        if scope and own:
            for kind, label in archetypes(matchups, own, foe):
                patterns[(scope[1] or scope[0], tuple(sorted(own)), kind, label)][battle.result] += 1
        if battle.result != "L":
            continue
        loss = dict(line=row.line, league=row.league, dates=row.dates, set_number=row.set_number,
                    set_header=row.set_header, own_team=battle.team, opponent_team=battle.opponents,
                    observed_lead=battle.lead, note=battle.note.strip() if battle.note else None)
        lead = names.resolve(battle.lead) if battle.lead else None
        try:
            if not own or not all(own):
                raise ValueError("Missing or unresolved own team")
            if not all(foe):
                raise ValueError("Incomplete or unresolved opponent team")
            if battle.lead and lead not in own:
                raise ValueError("Explicit lead does not resolve to a teammate")
            simulation = matchups.simulate(row, own, foe, lead)
            status, candidate = assessment(simulation)
            loss.update(status=status, candidate=candidate, simulation=simulation)
            if status == "unresolved":
                loss["reason"] = "; ".join(sorted({cell["reason"] for scenario in simulation["scenarios"]
                                                   for cell in scenario["cells"]}))
        except (ValueError, KeyError, SpecialMechanicRequired) as exc:
            loss.update(status="skipped", reason=str(exc).strip("'"))
        losses.append(loss)
    weaknesses = []
    for (fmt, team, kind, label), outcomes in sorted(patterns.items()):
        total = sum(outcomes.values())
        if outcomes["L"] >= 2 and outcomes["L"] / total >= .6:
            weaknesses.append(dict(format=fmt, team=team, kind=kind, label=label,
                                   wins=outcomes["W"], losses=outcomes["L"], ties=outcomes["T"],
                                   action="Practice the opening and switch response for this pattern."))
    return dict(season=season, battles=sum(totals.values()), wins=totals["W"],
                losses=totals["L"], ties=totals["T"], loss_status=dict(Counter(x["status"] for x in losses)),
                weakness_rule="At least two logged losses and a 60% loss share for the same team and format.",
                eligible_for_strategic_ranking=False,
                pages=page_trends(entries, names, battle_offset=battle_offset),
                assumptions=[
                    "Full-health starts with the written opponent order, modeled builds, fixed policies and seeds.",
                    "Without an explicit own lead, results are practice leads for an unknown historical opening.",
                    "A simulated win is a practice hypothesis. It does not reconstruct historical play or prove a missed win.",
                ], reviews=losses, weak_archetypes=weaknesses)


def render(report):
    lines = ["GBL loss review" + (f" · {report['season']}" if report["season"] else ""),
             f"{report['battles']} battles · {report['wins']}W / {report['losses']}L / {report['ties']}T"]
    lines.extend(f"- {name.replace('_', ' ')} {count}" for name, count in report["loss_status"].items())
    lines.append("\nLosses")
    if not report["reviews"]:
        lines.append("- No losses logged.")
    for row in report["reviews"]:
        foe = " / ".join(name or "?" for name in row["opponent_team"])
        detail = row.get("reason") or row["status"].replace("_", " ")
        if candidate := row.get("candidate"):
            detail += f". Practice {candidate['lead']} lead with {candidate['policy']} ({candidate['wins']} model wins)"
            if candidate["first_swap"]:
                detail += f". Example opening switch {candidate['first_swap']}"
        lines.append(f"- Line {row['line']} ({row['league'] or 'unknown league'}) vs {foe} · {detail}")
    lines.append("\nWeak opponent patterns")
    for row in report["weak_archetypes"]:
        lines.append(f"- {row['format']} / {' + '.join(row['team'])} vs {row['kind'].replace('_', ' ')}"
                     f" {row['label']} · {row['wins']}W / {row['losses']}L / {row['ties']}T."
                     f" {row['action']}")
    if not report["weak_archetypes"]:
        lines.append("- No repeated weakness met the sample threshold.")
    lines.extend(["", render_pages(report["pages"]), "", *report["assumptions"]])
    return "\n".join(lines)


def add_arguments(parser):
    parser.add_argument("log", type=Path, help="Local UTF-8 shorthand battle log")
    parser.add_argument("--league", help="Format for logs without a league section")
    parser.add_argument("--builds", type=Path, help="Optional JSON array of exact own Box build objects")
    parser.add_argument("--page", type=int, metavar="N",
                        help=f"Review only page N of the log ({PAGE_SIZE} battles per page, starting at 1)")
    parser.add_argument("--markdown-out", type=Path, help="Write a page-trend Markdown summary to a new file")
    parser.add_argument("--csv-out", type=Path, help="Write page-trend rows to a new CSV file")
    parser.add_argument("--json", action="store_true", help="Include scenario evidence and modeled builds as JSON")


def run(args):
    season, entries = parse_review_log(args.log.read_text(encoding="utf-8-sig"), initial_league=args.league)
    if not entries:
        raise ValueError("No W/L/T battles found in the log")
    battle_offset = 0
    if args.page is not None:
        last_page = (len(entries) + PAGE_SIZE - 1) // PAGE_SIZE
        if not 1 <= args.page <= last_page:
            raise ValueError(f"--page must be between 1 and {last_page} for this log")
        battle_offset = (args.page - 1) * PAGE_SIZE
        entries = entries[battle_offset:battle_offset + PAGE_SIZE]
    use_overlay = re.search(r"\b(?:season\s+29|daydream destinations)\b", season or "", re.I)
    profile = DAYDREAM_DESTINATIONS if use_overlay else None
    overrides = json.loads(args.builds.read_text(encoding="utf-8-sig")) if args.builds else []
    if not isinstance(overrides, list):
        raise ValueError("--builds must contain an array of Box build objects")
    report = review(season, entries, Matchups(Catalog.pinned(season=profile), overrides),
                    battle_offset=battle_offset)
    report["catalog"] = profile or "pinned"
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="countercurrent review-log", description=__doc__,
        epilog="Use Swap: NAME immediately before a battle to record its first voluntary switch. "
                "Page trends count W/L/T in log order and keep the final partial 100-battle page.")
    add_arguments(parser)
    args = parser.parse_args(argv)
    try:
        targets = [path.resolve() for path in (args.markdown_out, args.csv_out) if path is not None]
        if len(targets) != len(set(targets)):
            raise ValueError("Markdown and CSV outputs must be distinct")
        for target in targets:
            if target.exists():
                raise ValueError(f"Output already exists: {target}")
        report = run(args)
        if args.markdown_out:
            with args.markdown_out.open("x", encoding="utf-8") as stream:
                stream.write(render_pages(report["pages"], markdown=True) + "\n")
        if args.csv_out:
            with args.csv_out.open("x", encoding="utf-8", newline="") as stream:
                write_csv(report["pages"], stream)
    except (ValueError, OSError, KeyError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2) if args.json else render(report))


if __name__ == "__main__":
    main()

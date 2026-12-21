"""Render saved Box, battle log and hunt reports as one offline Markdown or JSON digest."""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
from math import isclose, isfinite
import os
from pathlib import Path
import re
import sys

from . import box_query

EXAMPLES = box_query.EXAMPLES.parent
BASELINES = box_query.EXAMPLES / "baselines"
BATTLES = EXAMPLES / "report-summary/battle-summary.json"
TRADES = EXAMPLES / "trade-list/trade-list.json"
FORMATS = {
    "little": "500 CP",
    "great": "GL", "great-mega": "GL Mega", "ultra": "UL", "ultra-mega": "UL Mega",
    "master": "ML", "master-mega": "ML Mega",
}
HUNTS = {"missing": "Find", "over_cap": "Find lower CP", "replaceable": "Improve IVs"}


def _read(path):
    value = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object in {path.name}")
    return value


def _id(value):
    # Only render machine IDs, never free-form log names or Markdown.
    if not isinstance(value, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", value):
        raise ValueError("Expected a species or cup ID")
    return value


def _count(value):
    if type(value) is not int or value < 0:
        raise ValueError("Expected a nonnegative integer count")
    return value


def _baseline(report):
    fmt = report["format"]
    cup = report.get("cup")
    if report.get("mode") != "box" or fmt not in box_query.FORMATS:
        raise ValueError("Use a saved Box baseline for a supported league or cup")
    label = FORMATS[fmt]
    if cup:
        name = _id(cup).replace("-", " ").replace("_", " ").title()
        label = f"{name} Cup ({label})" if not name.endswith(" Cup") else f"{name} ({label})"
    # Use the saved query's ranking even if a JSON tool reordered the index keys.
    screen = box_query.query(report)
    saved = screen["saved_orders"]
    total = _count(report["baseline_orders"])
    weight = _count(report["weight"])
    if not saved or saved > total or not weight:
        raise ValueError(f"Invalid {label} orders or panel weight")
    best = screen["results"][0]
    team = [_id(build["species_id"]) for build in best["team"]]
    wins, ties, losses = (_count(best[k]) for k in ("wins", "ties", "losses"))
    adverse, recovered = (_count(best[k]) for k in ("lead_losses", "recovery_wins"))
    score = (wins + ties / 2) / weight
    if (len(set(team)) != 3 or len(team) != 3 or wins + ties + losses != weight
            or not isclose(best["score"], score) or recovered > min(adverse, wins) or adverse > weight):
        raise ValueError(f"Inconsistent {label} team or counts")
    return dict(format=fmt, cup=cup, label=label, team=team, score=score, wins=wins,
                ties=ties, losses=losses, weight=weight, lead_losses=adverse,
                recovery_wins=recovered, saved_orders=saved, tested_orders=total,
                opponents=_count(report["opponents"]))


def _baselines(reports):
    if not reports:
        raise ValueError("No saved Box baselines found")
    tables = {}
    for report in reports:
        key = (report.get("cup") or "", report["format"])
        if key in tables:
            raise ValueError("Duplicate format and cup")
        tables[key] = _baseline(report)
    order = sorted(tables, key=lambda k: (k[0], list(box_query.FORMATS).index(k[1])))
    return [tables[key] for key in order]


def _team_table(teams):
    rows = []
    for team in teams:
        recovery = (f"{team['recovery_wins']}/{team['lead_losses']}" if team["lead_losses"] else "—")
        lineup = " → ".join(team["team"])
        rows.append(f"| {team['label']} | {lineup} | {team['score']:.2%} | {recovery} | "
                    f"{team['saved_orders']}/{team['tested_orders']} | {team['opponents']} |")
    return [
        "## Best saved Box teams", "",
        "| Format | Lead → second → third | Score | Recoveries | Orders saved/tested | Opponents |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
        *rows, "",
        "Each score uses its own modeled panel and counts ties as half a win. "
        "Recoveries show weighted wins over adverse starts. These teams do not establish ownership.", "",
    ]


def _record(row):
    n, wins, losses, ties = (_count(row[k]) for k in ("battles", "wins", "losses", "ties"))
    if n != wins + losses + ties:
        raise ValueError("Battle count disagrees with wins, losses and ties")
    return dict(battles=n, wins=wins, losses=losses, ties=ties, win_rate=wins/n if n else None)


def _season(report, top):
    if "battles" not in report:
        raise ValueError("Use battle_log summary JSON from stdout, not the --meta-out Box panel")
    season = _record(report)
    total = season["battles"]
    partial = _count(report["incomplete_opponent_battles"])
    unresolved = set(report["unresolved_opponent_names"])
    if partial > total:
        raise ValueError("More incomplete opponents than battles")
    export = report.get("meta_export")
    fmt = export["format"] if export else None
    if fmt is not None and fmt not in FORMATS:
        raise ValueError("Unknown battle format")
    season.update(sample=bool(report.get("sample")), format=fmt,
                  incomplete_opponent_battles=partial, unresolved_count=len(unresolved))
    for key in ("opponent_species", "opponent_leads"):
        rows = []
        for row in report[key] if total else ():
            if row["species"] in unresolved:
                continue
            stats = _record(row)
            if not 0 < stats["battles"] <= total:
                raise ValueError(f"Invalid {key} frequency")
            rows.append(dict(stats, species=_id(row["species"]), share=stats["battles"]/total))
        rows.sort(key=lambda row: (-row["battles"], row["species"]))
        season[key] = rows[:top]
    return season


def _wlt(row):
    return f"{row['wins']}–{row['losses']}–{row['ties']}"


def _observations(season):
    label = f' · {FORMATS[season["format"]]}' if season["format"] else ""
    lines = [f"## Observed opponents{label}", ""]
    if season["sample"]:
        lines += ["**Fictional battle-log example.**", ""]
    if not season["battles"]:
        return lines + ["No battles recorded.", ""]
    lines += [
        f"**{season['battles']} battles** · {_wlt(season)} W–L–T · {season['win_rate']:.1%} wins · "
        f"{season['incomplete_opponent_battles']} incomplete lineups · "
        f"{season['unresolved_count']} unresolved names", "",
        "Shares use all logged battles. Win rates include ties in the denominator. "
        "Unresolved labels are omitted.", "",
    ]
    for key, label in (("opponent_species", "Species"), ("opponent_leads", "Lead")):
        if not season[key]:
            continue
        lines += [f"| {label} | Seen | Share of battles | W–L–T against | Win rate |",
                  "| --- | ---: | ---: | ---: | ---: |"]
        for row in season[key]:
            lines.append(f"| {row['species']} | {row['battles']} | {row['share']:.1%} | "
                         f"{_wlt(row)} | {row['win_rate']:.1%} |")
        lines.append("")
    return lines


def _gain(upgrade):
    fmt = FORMATS[upgrade["format"]]
    gain = upgrade["gain_pp"]
    if gain is None:
        return f"{fmt} first team"
    return f"{fmt} +{gain:.1f} pp" if gain else f"{fmt} unchanged"


def _trades(report, top):
    version = report.get("schema_version")
    if (type(version) is not int or version != 1 or not isinstance(report.get("priorities"), list)
            or not isinstance(report.get("sample"), bool)):
        raise ValueError("Expected trade-list.json schema version 1")
    rows = report["priorities"]
    hunts = []
    investments = defaultdict(list)
    for rank, row in enumerate(rows, 1):
        if _count(row["rank"]) != rank:
            raise ValueError("Expected trade priorities in saved rank order")
        sid = _id(row["species_id"])
        action = row["action"]
        if action == "max":
            investments[row["copies"][0]["index"]].append(sid)
        if action not in HUNTS or len(hunts) == top:
            continue
        upgrades = []
        for upgrade in row["upgrades"]:
            gain = upgrade["gain_pp"]
            if gain is not None and (type(gain) not in (float, int) or not isfinite(gain) or not 0 <= gain <= 100):
                raise ValueError("Invalid saved score gain")
            if upgrade["format"] not in FORMATS:
                raise ValueError("Unknown upgrade format")
            upgrades.append(dict(format=upgrade["format"], gain_pp=gain))
        if any(fmt not in FORMATS for fmt in row["formats"]):
            raise ValueError("Unknown trade format")
        hunts.append(dict(rank=rank, species_id=sid, action=action, formats=list(row["formats"]),
                          trade_for=[_id(s) for s in row["trade_for"]],
                          components=bool(row["components"]), upgrades=upgrades))
    return dict(sample=report["sample"], scan_count=_count(report["scan_count"]),
                target_count=len(rows), review_count=len(report["review_scans"]),
                priorities=hunts, power_up_groups=list(investments.values())[:top])


def _hunts(report):
    lines = ["## Hunt and trade priorities", ""]
    if report["sample"]:
        lines += ["**Fictional Poké Genie scans.**", ""]
    lines += [
        f"{report['scan_count']} scans · {report['target_count']} targets · "
        f"{report['review_count']} scans to review", "",
        "Ranks and percentage-point gains come from the hunt report's own panels. "
        "A missing scan does not prove a missing Pokémon.", "",
    ]
    hunts = []
    for row in report["priorities"]:
        rank, sid, action = row["rank"], row["species_id"], row["action"]
        requests = row["trade_for"]
        joiner = " + " if row["components"] else " or "
        route = joiner.join(requests) or "Hunt / special access"
        formats = ", ".join(FORMATS[f] for f in row["formats"])
        gain = ", ".join(_gain(u) for u in row["upgrades"]) or "—"
        hunts.append(f"| {rank} | {sid} | {formats} | {HUNTS[action]} | {route} | {gain} |")
    if hunts:
        lines += ["| Rank | Target | Formats | Goal | Request or hunt | Saved gain |",
                  "| ---: | --- | --- | --- | --- | --- |", *hunts, ""]
    else:
        lines += ["No open hunts in the saved priorities.", ""]
    if report["power_up_groups"]:
        choices = [" / ".join(ids) for ids in report["power_up_groups"]]
        lines += ["**Power-up candidates** · " + " · ".join(choices), "",
                  "Forms grouped with / share one scan. Check competing roles before spending XL.", ""]
    return lines


def build_summary(baselines, battle_summary, trade_list, *, top=5):
    """Project only public aggregate fields. Never copy notes or scan identities."""
    if type(top) is not int or top < 1:
        raise ValueError("--top must be positive")
    return dict(schema_version=1, baselines=_baselines(baselines),
                season=_season(battle_summary, top), trades=_trades(trade_list, top))


def render_markdown(summary):
    lines = ["# Countercurrent digest", "", *_team_table(summary["baselines"]),
             *_observations(summary["season"]), *_hunts(summary["trades"])]
    return "\n".join(lines)


def render_json(summary):
    return json.dumps(summary, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n"


def markdown(baselines, battle_summary, trade_list, *, top=5):
    """Compatibility wrapper for existing callers."""
    return render_markdown(build_summary(baselines, battle_summary, trade_list, top=top))


def _from_log(path):
    # Explicit shorthand input only. The usual saved-report path imports no engine.
    source = path.read_text(encoding="utf-8-sig")
    if source.lstrip().startswith("{"):
        raise ValueError("Pass saved battle_log JSON with --battle-summary")
    from . import battle_log
    sets = battle_log.parse_log(source)
    names = battle_log.SpeciesNames(battle_log.Catalog.pinned(season=battle_log.DAYDREAM_DESTINATIONS))
    return battle_log.summarize(sets, names)


def add_arguments(parser):
    box = parser.add_mutually_exclusive_group()
    box.add_argument("--baselines-dir", type=Path, default=BASELINES, help="Directory of Box baseline JSONs")
    box.add_argument("--baseline", type=Path, action="append", help="Use only these reports (repeatable)")
    logs = parser.add_mutually_exclusive_group()
    logs.add_argument("--battle-summary", type=Path, default=BATTLES, help="Saved battle_log stdout JSON")
    logs.add_argument("--battle-log", type=Path, help="Optional shorthand text log instead of saved stats")
    parser.add_argument("--trade-list", type=Path, default=TRADES, help="Saved trade-list.json")
    parser.add_argument("--top", type=int, default=5, help="Maximum rows per opponent and priority list")
    formats = parser.add_mutually_exclusive_group()
    formats.add_argument("--format", choices=("markdown", "json"), default="markdown")
    formats.add_argument("--json", action="store_const", const="json", dest="format",
                         help="Shorthand for --format json")
    parser.add_argument("--output", "-o", type=Path, help="Fresh output file (default stdout)")


def load_summary(args):
    paths = args.baseline or sorted(args.baselines_dir.glob("*.json"))
    battles = _from_log(args.battle_log) if args.battle_log else _read(args.battle_summary)
    return build_summary([_read(path) for path in paths], battles, _read(args.trade_list), top=args.top)


def emit(parser, args):
    try:
        summary = load_summary(args)
        report = render_json(summary) if args.format == "json" else render_markdown(summary)
        if args.output:
            with open(args.output, "x", encoding="utf-8", newline="\n",
                      opener=lambda path, flags: os.open(path, flags, 0o600)) as stream:
                stream.write(report)
        else:
            sys.stdout.write(report)
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError, ArithmeticError) as exc:
        parser.error(f"Cannot create digest: {exc}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    add_arguments(parser)
    emit(parser, parser.parse_args(argv))


if __name__ == "__main__":
    main()

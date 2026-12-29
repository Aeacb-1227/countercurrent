"""Rank hunts, remote trade requests and power-ups from saved box screens and Poké Genie."""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from itertools import combinations
import json
from pathlib import Path
import re

from .box_query import EXAMPLES, FORMATS as BOX_FORMATS, saved_rows
from .catalog import Catalog, battle_stats
from .experiment_cache import digest
from .iv_analysis import iv_options, relative_stat_product
from .legality import modeled_acquisition_minima
from .pokegenie_storage import Projections, private_path, read_scans, scan_gender
from .rulesets import is_mega_form
from .season_overlay import DAYDREAM_DESTINATIONS as SEASON

FORMATS_SHORT = {"great": "GL", "great-mega": "GL Mega",
                 "ultra": "UL", "ultra-mega": "UL Mega",
                 "master": "ML", "master-mega": "ML Mega"}
FORMATS = {name: BOX_FORMATS[name] for name in FORMATS_SHORT}
# Capped leagues share the stat-product keep screen. Master stays uncapped.
CAPPED_LEAGUES = {"great": ("Great League", 1500), "ultra": ("Ultra League", 2500)}
# A trade for a component does not confer a fusion, crown or its resources.
COMPONENTS = {
    "kyurem_black": ("kyurem", "zekrom"),
    "kyurem_white": ("kyurem", "reshiram"),
    "necrozma_dusk_mane": ("necrozma", "solgaleo"),
    "necrozma_dawn_wings": ("necrozma", "lunala"),
    "calyrex_ice_rider": ("calyrex", "glastrier"),
    "zacian_crowned_sword": ("zacian_hero",),
    "zamazenta_crowned_shield": ("zamazenta_hero",),
}
ACTIONS = {
    "missing": "Find a copy",
    "over_cap": "Find a lower-level copy",
    "replaceable": "Seek better IVs before investing",
    "max": "Consider powering up for ML",
    "review": "Check in game before investing",
    "covered": "Keep for GL",
    "maxed": "Check power-up cap or Buddy boost",
}


def remote_tradeable(record):
    """Species-level screen only. The game must still approve the actual copy."""
    tags = set(record.get("tags", ()))
    sid = record["speciesId"]
    return (sid not in COMPONENTS and sid not in {"necrozma_ultra", "eternatus_eternamax"}
            and not tags.intersection({"untradeable", "shadow", "mega"})
            and ("mythical" not in tags or sid in {"meltan", "melmetal"}))


def _components(record):
    sid = record["speciesId"]
    if is_mega_form(record):
        base = re.split("_(?:mega|primal)", sid, maxsplit=1)[0]
        return (base + ("_purified" if sid.endswith("_purified") else ""),)
    return COMPONENTS.get(sid, ())


def _screen(report, fmt, catalog):
    """Preserve saved order, counting each trio of exact forms just once."""
    if (not isinstance(report, dict) or report.get("format") != fmt
            or report.get("ruleset", FORMATS[fmt]) != FORMATS[fmt]
            or report.get("mode") not in ("meta", "box") or report.get("cup")
            or report.get("season", SEASON) != SEASON or "addition" in report):
        raise ValueError(f"Expected a standard {fmt} meta or box report without additions")

    def members(items):
        if not isinstance(items, list) or not items:
            raise ValueError(f"Empty or invalid {fmt} pool or team")
        ids = []
        for build in items:
            sid = build.get("species_id") if isinstance(build, dict) else build
            if not isinstance(sid, str) or sid not in catalog.species:
                raise ValueError(f"Unknown {fmt} form {sid!r}")
            if is_mega_form(catalog.species[sid]) and not fmt.endswith("-mega"):
                raise ValueError(f"Mega outside a Mega format in {fmt}")
            ids.append(sid)
        return ids

    pool = set(members(report.get("box")))
    shortlist = report.get("baseline")
    if not isinstance(shortlist, list) or not shortlist:
        raise ValueError(f"Missing ranked baseline for {fmt}")
    try:
        rows = saved_rows(report)
    except (KeyError, TypeError, ValueError, AttributeError, IndexError, ZeroDivisionError) as exc:
        raise ValueError(f"Invalid {fmt} order index") from exc
    if len(rows) < len(shortlist):
        raise ValueError(f"Incomplete {fmt} order index")
    teams = []
    seen = set()
    previous = 1
    for rank, row in enumerate(rows, 1):
        if not isinstance(row, dict):
            raise ValueError(f"Invalid {fmt} baseline row")
        if rank <= len(shortlist):
            shown = shortlist[rank - 1]
            if (not isinstance(shown, dict) or shown.get("team") != row.get("team")
                    or shown.get("score") != row.get("score")):
                raise ValueError(f"Order index disagrees with {fmt} baseline")
        team = members(row.get("team"))
        score = row.get("score")
        if (len(team) != 3 or len({catalog.species[s]["dex"] for s in team}) != 3
                or not pool.issuperset(team) or sum(is_mega_form(catalog.species[s]) for s in team) > 1
                or type(score) not in (int, float) or not 0 <= score <= previous):
            raise ValueError(f"Invalid team or score at {fmt} rank {rank}")
        previous = score
        if frozenset(team) not in seen:
            seen.add(frozenset(team))
            teams.append(dict(format=fmt, rank=rank, team=team, score=score))
    return pool, teams, len(rows)


def _shiny(scan):
    value = scan.raw.get("Shiny", "").casefold()
    if value in ("yes", "true", "1", "y", "shiny", "✨"):
        return True
    if value in ("no", "false", "0", "n"):
        return False
    return None


def _inventory(scans, projections):
    """Index each distinct CSV row once per reachable form, with unresolved scans held out."""
    inventory = defaultdict(list)
    reviews = []
    for scan in sorted(scans, key=lambda s: s.index):
        sid = projections.identify(scan)
        if not sid:
            reviews.append(dict(index=scan.index, reasons=["Unresolved species, form or status"]))
            continue
        record = projections.catalog.species[sid]
        floor, minimum = modeled_acquisition_minima(record, "source_released")
        levels = [level for level in scan.levels if level >= floor
                  and (stats := battle_stats(record, scan.ivs, level, projections.cpms)).cp == scan.cp
                  and stats.hp == scan.hp]
        if not levels or any(v < m for v, m in zip(scan.ivs, minimum)):
            reviews.append(dict(index=scan.index, reasons=["Check CP, HP, IVs and level range"]))
            continue
        gender = scan_gender(scan)
        targets, issues = projections.reachable(sid, gender, scan.ivs)
        if issues:
            reviews.append(dict(index=scan.index, reasons=list(issues)))
        if not gender and issues:
            # Keep the source and gender-independent options only.
            male, _ = projections.reachable(sid, "male", scan.ivs)
            female, _ = projections.reachable(sid, "female", scan.ivs)
            targets = sorted(set(male).intersection(female))
        tags = record.get("tags", ())
        shiny = _shiny(scan)
        shadow = "shadow" in tags
        good = min(scan.ivs) >= 14
        copy = dict(index=scan.index, source=sid, cp=scan.cp, ivs=list(scan.ivs),
                    levels=levels, shiny=shiny, shadow=shadow,
                    hundo=scan.ivs == (15, 15, 15), good_shiny=bool(shiny and good),
                    good_shadow=shadow and good)
        for target in targets:
            inventory[target].append(copy)
    return inventory, reviews


def _capped_copy(projections, record, copy, reference, league_name):
    # Only an active Mega/Primal can receive the hypothetical capped downscaling.
    # Otherwise the copy must fit even at the highest reconciled scan level.
    floor = 1 if is_mega_form(record) else min(50, max(copy["levels"]))
    minimum, _ = modeled_acquisition_minima(record, "source_released")
    stats = projections.best(record["speciesId"], tuple(copy["ivs"]), league_name,
                             50, max(floor, minimum))
    if not stats:
        return None
    pct = relative_stat_product(stats, reference)
    return dict(copy, projected_cp=stats.cp, projected_level=stats.level,
                stat_product_pct=round(pct, 4), quality="covered" if pct >= 99.5 else "replaceable")


def _action_text(row):
    if row["action"] == "covered":
        return "Keep for " + FORMATS_SHORT[row["league"]]
    return ACTIONS[row["action"]]


def _master_copy(copy, record, cpms):
    # With identical Atk/Def, the remaining battle stat is integer HP.
    equivalent = []
    if copy["ivs"][:2] == [15, 15] and not copy["hundo"]:
        equivalent = [level for level in (50, 51)
                      if battle_stats(record, tuple(copy["ivs"]), level, cpms).hp
                      == battle_stats(record, (15, 15, 15), level, cpms).hp]
    if copy["hundo"] or 50 in equivalent or copy["good_shiny"] or copy["good_shadow"]:
        quality = "maxed" if max(copy["levels"]) >= 50 else "max"
    elif 51 in equivalent:
        quality = "review"  # Only equivalent while using the team's Buddy slot.
    else:
        quality = "replaceable"
    return dict(copy, quality=quality, matches_hundo_at=equivalent)


def _copy_order(copy):
    return (copy["quality"] == "replaceable", copy["quality"] == "review",
            -copy.get("stat_product_pct", 0),
            not copy["hundo"], -sum(copy["ivs"]), -copy["ivs"][0],
            -min(copy["levels"]), copy["index"])


def _target(projections, inventory, league, sid):
    species = projections.catalog.species
    record = species[sid]
    copies = []
    over_cap = []
    if league in CAPPED_LEAGUES and inventory[sid]:
        league_name, cap = CAPPED_LEAGUES[league]
        floor, minimum = modeled_acquisition_minima(record, "source_released")
        reference = iv_options(record, projections.cpms, cp_cap=cap, min_level=floor, min_ivs=minimum,
                               top_n=1).top_stat_product
        for item in inventory[sid]:
            projected = _capped_copy(projections, record, item, reference, league_name)
            if projected:
                copies.append(projected)
            else:
                over_cap.append(item["index"])
    elif league == "master":
        copies = [_master_copy(item, record, projections.cpms) for item in inventory[sid]]
    copies.sort(key=_copy_order)
    parts = _components(record)
    missing_parts = [part for part in parts if not inventory[part]]
    if copies:
        action = copies[0]["quality"]
    else:
        action = "over_cap" if over_cap else "missing"
    if action == "missing" and parts and not missing_parts:
        action = "review"
    if (action == "replaceable" and not remote_tradeable(record)
            and "shadow" not in record.get("tags", ()) and not parts):
        action = "review"
    trade = []
    if action in ("missing", "over_cap", "replaceable"):
        options = missing_parts if action == "missing" and parts else parts[:1] or (sid,)
        trade = [s for s in options if remote_tradeable(species[s])]
        if "melmetal" in trade:
            trade.append("meltan")
    return dict(league=league, species_id=sid, name=record["speciesName"], formats=[],
                action=action, copies=copies, over_cap=over_cap, components=list(parts),
                missing_components=missing_parts if not copies else [],
                direct_remote_trade=remote_tradeable(record), trade_for=trade, teams=[], upgrades=[])


def _can_supply(members, inventory, target=None):
    # A single Eevee cannot supply two evolutions. An existing fusion component
    # also cannot fill a teammate's slot after the missing component arrives.
    slots = [{c["index"] for c in row["copies"]} for row in members]
    if target is not None:
        if target["action"] not in ("missing", "over_cap") or len(target["missing_components"]) > 1:
            return False
        for sid in target["components"]:
            if sid not in target["missing_components"]:
                slots.append({c["index"] for c in inventory[sid]})
    # At most three slots. Every subset must have at least as many distinct
    # copies as slots, without enumerating the whole Cartesian product.
    return all(len(set.union(*group)) >= size for size in range(1, len(slots) + 1)
               for group in combinations(slots, size))


def _priority(row):
    teams = row["teams"]
    gains = [u["gain_pp"] for u in row["upgrades"] if u["gain_pp"]]
    return (row["action"] in ("covered", "maxed"),
            -len(gains), -max(gains, default=0),
            -sum(t["one_short"] for t in teams),
            -len({t["format"] for t in teams}), -len(teams),
            min((t["rank"] for t in teams), default=0), -len(row["formats"]),
            tuple(ACTIONS).index(row["action"]), row["species_id"], row["league"])


def generate(scans, reports, *, catalog=None, sample=False):
    """Build the same JSON-compatible plan regardless of CSV or mapping iteration order."""
    catalog = catalog or Catalog.pinned(season=SEASON)
    if set(reports) != set(FORMATS_SHORT):
        raise ValueError("Provide exactly " + ", ".join(FORMATS_SHORT))
    scans = list(scans)
    if not scans:
        raise ValueError("No Poké Genie scans")
    projections = Projections(catalog)
    inventory, reviews = _inventory(scans, projections)
    targets = {}
    sources = {}
    for fmt in FORMATS_SHORT:
        report = reports[fmt]
        pool, teams, orders = _screen(report, fmt, catalog)
        shown = len(report["baseline"])
        sources[fmt] = dict(mode=report["mode"], sha256=digest(report), forms=len(pool),
                            saved_orders=orders, shortlist=shown, distinct_trios=len(teams))
        league = fmt.split("-")[0]
        for sid in sorted(pool):
            if (league, sid) not in targets:
                targets[league, sid] = _target(projections, inventory, league, sid)
            targets[league, sid]["formats"].append(fmt)
        # Rows are ranked. Record the best accessible order and the first
        # order each single missing form would open on this same panel.
        available = None
        upgrades = {}
        for team in teams:
            trio = [targets[league, sid] for sid in team["team"]]
            if available is None and _can_supply(trio, inventory):
                available = team
            for target in trio:
                partners = [row for row in trio if row is not target]
                one_short = _can_supply(partners, inventory, target)
                if one_short:
                    upgrades.setdefault(target["species_id"], team)
                if team["rank"] <= shown:
                    target["teams"].append(dict(team, one_short=one_short))
        sources[fmt]["best_available"] = available
        for sid, team in upgrades.items():
            gain = None if available is None else round(100 * max(0, team["score"] - available["score"]), 6)
            targets[league, sid]["upgrades"].append(dict(team, gain_pp=gain))

    priorities = sorted(targets.values(), key=_priority)
    requests = defaultdict(list)
    shared = defaultdict(list)
    for rank, row in enumerate(priorities, 1):
        row["rank"] = rank
        for sid in row["trade_for"]:
            requests[sid].append(rank)
        if row["copies"]:
            shared[row["copies"][0]["index"]].append(rank)
    # Flag valuable copies outside the Master sample without inventing battle evidence.
    represented = {c["index"] for row in priorities if row["league"] == "master"
                   for c in row["copies"]}
    other = [c for sid in sorted(inventory) for c in inventory[sid]
             if sid == c["source"] and c["index"] not in represented
             and (c["hundo"] or c["good_shiny"] or c["shadow"])]
    return dict(schema_version=1, sample=sample, scan_count=len(scans), reports=sources,
                priorities=priorities, review_scans=reviews, outside_master=other,
                trade_requests=[dict(species_id=s, ranks=r) for s, r in requests.items()],
                shared_choices={i: ranks for i, ranks in shared.items() if len(ranks) > 1})


def _index(value):
    # The export's Index may contain Markdown punctuation or even a newline.
    return "scan " + re.sub(r"([^A-Za-z0-9 -])", r"\\\1", " ".join(value.split()))


def _copy_text(copy):
    flags = []
    if copy["hundo"]:
        flags.append("4*")
    if copy["shiny"]:
        flags.append("shiny")
    if copy["shadow"]:
        flags.append("shadow")
    if "stat_product_pct" in copy:
        flags.append(f'{copy["stat_product_pct"]:.2f}% SP at {copy["projected_cp"]} CP')
    if copy.get("matches_hundo_at"):
        flags.append("4* stats at L" + "/".join(map(str, copy["matches_hundo_at"])))
    ivs = "/".join(map(str, copy["ivs"]))
    return ", ".join([f'{_index(copy["index"])} · {copy["source"]} · {copy["cp"]} CP · {ivs}', *flags])


def _requests(plan):
    groups = defaultdict(list)
    for request in plan["trade_requests"]:
        first = plan["priorities"][request["ranks"][0] - 1]
        if any(u["gain_pp"] for u in first["upgrades"]):
            label = "Improves a saved score"
        elif any(team["one_short"] for team in first["teams"]):
            label = "One form short"
        elif first["teams"]:
            label = "Other ranked teams"
        else:
            label = "Pool only"
        ranks = " / ".join(map(str, request["ranks"]))
        groups[label].append(f'`{request["species_id"]}` ({ranks})')
    return [f'- **{label}** — {", ".join(items)}' for label, items in groups.items()]


def _investments(plan):
    candidates = defaultdict(list)
    alternatives = defaultdict(list)
    for row in plan["priorities"]:
        if row["league"] != "master":
            continue
        for i, copy in enumerate(row["copies"]):
            if i == 0 and copy["quality"] in ("max", "maxed"):
                candidates[copy["index"]].append((row, copy))
            elif copy["quality"] == "replaceable" and row["action"] != "review":
                alternatives[copy["index"]].append(row["name"])
    lines = []
    for group in candidates.values():
        names = " / ".join(row["name"] for row, _ in group)
        copy = group[0][1]
        lines.append(f'- **{names}** — {_copy_text(copy)} ({ACTIONS[copy["quality"]]})')
    if not lines:
        lines.append("No qualifying Master League scans in these pools.")
    if alternatives:
        lines += ["", "### Replaceable for these Master roles", "",
                  "Seek better IVs before using XL. Check other roles and collection value first.", ""]
        lines += [f'- {_index(index)} — {", ".join(names)}' for index, names in alternatives.items()]
    return lines


def markdown(plan):
    lines = ["# Hunt, trade and power-up priorities", ""]
    if plan["sample"]:
        lines += ["**Example only. These scans are fictional.**", ""]
    lines += [
        f'{plan["scan_count"]} scans · {len(plan["review_scans"])} to review · '
        f'{len(plan["priorities"])} form and league targets', "",
        "Missing means absent from the usable scans in this export. Confirm moves, resources "
        "and form access before spending. No row recommends transferring a copy.", "",
        "## Best available teams by form", "",
        "This compares saved orders using the forms the scans can supply. "
        "The scores use the report's builds and opponents. Actual IVs and moves can change the result.", "",
        "| Format | Orders checked | Best available order | Saved score |",
        "| --- | ---: | --- | ---: |",
    ]
    for fmt, label in FORMATS_SHORT.items():
        source = plan["reports"][fmt]
        best = source["best_available"]
        order = " / ".join(best["team"]) if best else "No matching trio"
        score = f'{best["score"]:.1%}' if best else "—"
        lines.append(f'| {label} | {source["saved_orders"]} | {order} | {score} |')
    lines += ["", "## One form short", "",
              "Each line shows the best saved team that adding one form could unlock. "
              "Gains are percentage points (pp) over the same panel's best available score. "
              "Without a matching trio there is no baseline for a gain.", ""]
    gaps = []
    for row in plan["priorities"]:
        for team in row["upgrades"]:
            if team["gain_pp"] == 0:
                continue
            partners = " + ".join(s for s in team["team"] if s != row["species_id"])
            gain = f', +{team["gain_pp"]:.1f} pp' if team["gain_pp"] else ""
            gaps.append(f'- **{row["name"]}** with {partners} '
                        f'({FORMATS_SHORT[team["format"]]} rank {team["rank"]}, '
                        f'{team["score"]:.1%}{gain})')
    lines += gaps or ["No single missing form opens a better saved team or supplies a first matching trio."]
    lines += ["", "## Remote trade requests", "",
              "Numbers refer to the upgrade ranks below. "
              "Trades reroll IVs. Check the in-game tag, catch date, previous trades and restrictions.", ""]
    lines += _requests(plan) or ["No eligible requests."]
    hunts = [f'- **{row["name"]}** ({", ".join(FORMATS_SHORT[f] for f in row["formats"])})'
             for row in plan["priorities"] if not row["trade_for"]
             and row["action"] in ("missing", "over_cap", "replaceable")]
    if hunts:
        lines += ["", "## Hunt or check special access", "",
                  "These targets have no eligible remote trade request. Check current availability.", *hunts]
    lines += ["", "## Ranked upgrades", "",
              "The shortlist count uses distinct trios from each report's displayed results. "
              "A form outside that shortlist can still improve the best available team. "
              "A power-up candidate still needs a team worth building.", "",
              "| # | Target | Formats | Shortlist trios | Action | Best scan or requirements |",
              "| ---: | --- | --- | ---: | --- | --- |"]
    for row in plan["priorities"]:
        formats = ", ".join(FORMATS_SHORT[f] for f in row["formats"])
        evidence = str(len(row["teams"]))
        detail = []
        if row["copies"]:
            detail.append(_copy_text(row["copies"][0]))
        if row["components"]:
            detail.append("Requires " + " + ".join(row["components"]) + " and form access")
        if row["over_cap"]:
            detail.append("Over cap " + ", ".join(map(_index, row["over_cap"])))
        if row["trade_for"]:
            joiner = " + " if row["components"] else " or "
            detail.append("Hunt or request " + joiner.join(row["trade_for"]))
        elif not row["direct_remote_trade"] and not row["copies"]:
            detail.append("No direct trade")
        lines.append(f'| {row["rank"]} | {row["name"]} | {formats} | {evidence} '
                     f'| {_action_text(row)} | {" · ".join(detail)} |')
    lines += ["", "## Master League investment checks", "",
              "Consider a 4* (15/15/15), a copy matching 4* stats at the indicated level, "
              "or a shiny or Shadow with all IVs at least 14. "
              "A scan shared by multiple targets is one copy. "
              "Reserve any Great League or Ultra League copy first.", ""]
    lines += _investments(plan)
    if plan["shared_choices"]:
        lines += ["", "### Shared first choices", "",
                  "These ranks use the same scan. Check for competing roles before evolving or powering up.", ""]
        lines += [f'- {_index(index)} for ranks {", ".join(map(str, ranks))}'
                  for index, ranks in sorted(plan["shared_choices"].items())]
    if plan["outside_master"]:
        lines += ["", "### Special copies outside the Master pools", "",
                  "Keep for review. The saved Master teams give no reason to spend XL on these.", ""]
        for copy in plan["outside_master"]:
            flag = " · Meets the IV screen" if copy["hundo"] or copy["good_shiny"] or copy["good_shadow"] else ""
            lines.append("- " + _copy_text(copy) + flag)
    if plan["review_scans"]:
        lines += ["", "## Check these scans", ""]
        lines += [f'- {_index(row["index"])} — {", ".join(row["reasons"])}'
                  for row in plan["review_scans"]]
    lines += ["", "Great League SP compares stat product to the best modeled spread for that form "
              "at or below 1,500 CP through level 50. Ultra League SP uses the same comparison "
              "at or below 2,500 CP. Mega downscaling is hypothetical. "
              "See the JSON for all copies, ranks and team scores."]
    return "\n".join(lines) + "\n"


def write_reports(plan, directory):
    directory = private_path(directory)
    files = {"trade-list.md": markdown(plan),
             "trade-list.json": json.dumps(plan, ensure_ascii=False, sort_keys=True,
                                          indent=2, allow_nan=False) + "\n"}
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    for name in files:
        path = directory / name
        if path.exists() or path.is_symlink():
            raise ValueError(f"Choose a fresh output folder. {name} already exists")
    for name, contents in files.items():
        path = directory / name
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            path.chmod(0o600)
            stream.write(contents)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", "--csv", required=True, type=Path, help="Private Poké Genie CSV")
    parser.add_argument("--reports-dir", type=Path, default=EXAMPLES / "meta")
    for fmt in FORMATS_SHORT:
        parser.add_argument("--" + fmt, type=Path, help=f"Override {fmt}.json")
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--sample", action="store_true", help="Label fictional scans as an example")
    args = parser.parse_args(argv)
    try:
        reports = {}
        for fmt in FORMATS_SHORT:
            path = getattr(args, fmt.replace("-", "_")) or args.reports_dir / (fmt + ".json")
            reports[fmt] = json.loads(path.read_text(encoding="utf-8-sig"))
        with private_path(args.input).open(encoding="utf-8-sig", newline="") as stream:
            plan = generate(read_scans(stream), reports, sample=args.sample)
        write_reports(plan, args.output_dir)
    except (ValueError, OSError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

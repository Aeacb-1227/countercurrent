"""Conservative storage decisions and collision-checked in-game selectors."""
from collections import defaultdict
from dataclasses import asdict
import re

from .pokegenie_storage import LEAGUES

REVIEW_TAG = "PvP Review"


def iv_bucket(iv):
    return sum(iv >= threshold for threshold in (1, 6, 11, 15))


def selector(scan):
    return scan.dex, scan.cp, scan.hp, *map(iv_bucket, scan.ivs)


def search_groups(scans, rows, batch_tag):
    by_selector = defaultdict(list)
    for scan, row in zip(scans, rows, strict=True):
        by_selector[selector(scan)].append(row)
    searches = defaultdict(list)
    blocked = []
    blocked_transfers = []
    for values, group in sorted(by_selector.items()):
        wanted = {(r["action"], r["league_tag"]) for r in group}
        if len(wanted) != 1:
            blocked.extend(r["index"] for r in group)
            blocked_transfers.extend(r["index"] for r in group if r["action"] == "transfer")
            continue
        action, tag = wanted.pop()
        if action == "untag":
            continue
        dex, cp, hp, atk, defense, stamina = values
        query = f"#{batch_tag}&{dex}&cp{cp}&hp{hp}&{atk}attack&{defense}defense&{stamina}hp"
        searches[(action, tag)].append({"search": query, "indices": [r["index"] for r in group]})
    return {"groups": [{"action": action, "tag": tag, "selectors": items}
                       for (action, tag), items in searches.items()],
            "collision_indices": blocked,
            "manual_transfer_group": (
                {"search": f"#{batch_tag}&#{batch_tag} Transfer Reviewed",
                 "indices_to_tag_manually": blocked_transfers,
                 "tag": f"{batch_tag} Transfer Reviewed"}
                if blocked_transfers else None
            )}


def existing_tags(mapping, scans):
    known = {scan.index for scan in scans}
    if not isinstance(mapping, dict) or set(mapping) - known:
        raise ValueError("Tag map must use only exact CSV Index keys")
    for tags in mapping.values():
        if (not isinstance(tags, list) or any(tag not in LEAGUES for tag in tags)
                or len(set(tags)) != len(tags)):
            raise ValueError("Tag-map values must be lists of distinct exact league names")
    return mapping


def equivalent_key(scan, sid, levels):
    # Preserve different gender/evolution, historical equipment, catch-cup,
    # acquisition profiles, even when IVs match.
    raw = scan.raw
    fields = ("Gender", "Quick Move", "Charge Move", "Charge Move 2", "Catch Date",
              "Lucky", "Dust", "Marked for PvP use")
    return (sid, scan.ivs, scan.cp, scan.hp, levels, *(raw.get(key, "") for key in fields))


def is_favorite(scan):
    return scan.raw.get("Favorite", "").casefold() not in {"", "0", "no", "false"}


def nice_cp(cp, league):
    if league == "Great League":
        return {1500: 2, 1499: 1, 1498: 1}.get(cp, 0)
    return 0


def assign_slots(rows):
    candidates = defaultdict(dict)
    for row in rows:
        if row["action"] != "keep" or row["issues"]:
            continue
        for build in row["builds"]:
            league = build["league"]
            if (league not in LEAGUES or build["stats"] is None
                    or tuple(build["scan_levels"]) != row["scan_levels"]):
                continue
            for result in build["matchups"]:
                if result["status"] != "qualified":
                    continue
                key = build["species_id"], league, result["panel"]
                wins = frozenset(tuple(cell) for cell in result["wins"])
                cp = nice_cp(build["stats"]["cp"], league)
                profile = row, build, wins, cp
                previous = candidates[key].get(row["index"])
                if previous is None or (len(wins), build["s_rank"], cp) > (
                        len(previous[2]), previous[1]["s_rank"], previous[3]):
                    candidates[key][row["index"]] = profile

    # Keep evidence together by league and target, while comparing gains only
    # within the same panel. Each candidate must add a tested win to need slot 2.
    targets = defaultdict(lambda: defaultdict(dict))
    for (sid, league, panel), profiles in candidates.items():
        for index, profile in profiles.items():
            targets[sid, league][index][panel] = profile
    assignments = defaultdict(list)
    for (sid, league), profiles_by_index in sorted(targets.items()):
        def wins_by_panel(profiles):
            return {(panel, cell) for panel, profile in profiles.items() for cell in profile[2]}

        def preference(profiles):
            wins = wins_by_panel(profiles)
            return (any(profile[1]["s_rank"] for profile in profiles.values()),
                    len(wins), tuple(sorted(wins)), max(profile[3] for profile in profiles.values()))

        main = max(profiles_by_index, key=lambda index: preference(profiles_by_index[index]))
        assignments[main].append((sid, league, "main"))
        main_wins = wins_by_panel(profiles_by_index[main])
        alternatives = set(profiles_by_index) - {main}
        if alternatives:
            def gains(index):
                profiles = profiles_by_index[index]
                compared = {cell for cell in wins_by_panel(profiles) if cell[0] in profiles_by_index[main]}
                return len(compared - main_wins)

            secondary = max(sorted(alternatives), key=lambda index: (
                gains(index), len(wins_by_panel(profiles_by_index[index])),
                tuple(sorted(wins_by_panel(profiles_by_index[index]))),
                max(profile[3] for profile in profiles_by_index[index].values())))
            if gains(secondary):
                assignments[secondary].append((sid, league, "secondary"))

    for row in rows:
        slots = assignments[row["index"]]
        row["tested_slots"] = [{"species_id": sid, "league": league, "slot": slot}
                               for sid, league, slot in slots]
        if row["action"] == "keep":
            supported = {league for _, league, _ in slots}
            if row["league_tag"] not in supported:
                row["league_tag"] = next(iter(sorted(supported)), REVIEW_TAG)
                if supported:
                    row["reason"] = "selected tested PvP slot"
                elif row["reason"].startswith("qualified"):
                    row["reason"] = "additional or level-dependent build retained for review"


def analyze(scans, projections, matchups, tag_map):
    rows = []
    retained = set()
    for scan in sorted(scans, key=lambda s: (not is_favorite(s), not bool(tag_map.get(s.index)),
                                             not s.absolute_keep, s.index)):
        sid, levels, builds, issues = projections.project(scan)
        qualified = []
        s_rank = any(build["s_rank"] for build in builds)
        league_fit = set()
        for build in builds:
            league, stats, maximum = build["league"], build["stats"], build["max_level"]
            build["matchups"] = []
            if stats is None:
                continue
            if league in LEAGUES:
                league_fit.add(league)
            for panel in matchups.panels:
                # A level-50 panel can still evaluate the non-buddy profile.
                if panel.league != league or stats.species_id not in panel.allowed or stats.level > panel.max_level:
                    continue
                result = matchups.assess(stats, min(maximum, panel.max_level), panel)
                if result is None:
                    continue
                build["matchups"].append(result)
                if result["status"] == "qualified" and league in LEAGUES:
                    score = (len(result["wins"]), len(result["reference_wins"]),
                             build["s_rank"], nice_cp(stats.cp, league))
                    qualified.append((score, league, stats.species_id))
            build["stats"] = asdict(stats)

        tags = tag_map.get(scan.index, ())
        absolute = scan.absolute_keep
        favorite = is_favorite(scan)
        key = equivalent_key(scan, sid, levels)
        duplicate = key in retained
        # An equivalence removal needs resolved level evidence and a retained
        # copy. Incomplete cup evidence cannot establish different-IV dominance.
        if (duplicate and not absolute and not favorite and not issues and not tags
                and scan.raw.get("Catch Date") and scan.raw.get("Quick Move")
                and scan.raw.get("Charge Move")):
            action, tag, reason = "transfer", None, "retained equivalent specimen"
        else:
            retained.add(key)
            impossible_tags = [tag for tag in tags if tag not in league_fit]
            if (absolute or s_rank) and impossible_tags and not issues:
                action, tag, reason = "untag", impossible_tags[0], "protected copy cannot fit tagged league"
            elif qualified and not issues:
                _, tag, target = max(qualified)
                action, reason = "keep", f"qualified in supplied matchups as {target}"
            else:
                action, tag = "keep", REVIEW_TAG
                reason = "absolute keep" if absolute else "incomplete or borderline PvP evidence"
                if s_rank and not absolute:
                    reason = "S-rank candidate with incomplete or borderline matchup evidence"
        rows.append({"index": scan.index, "name": scan.raw["Name"], "form": scan.raw.get("Form"),
                     "dex": scan.dex, "gender": scan.raw.get("Gender"), "cp": scan.cp, "hp": scan.hp,
                     "ivs": scan.ivs, "species_id": sid, "scan_levels": levels,
                     "shadow_or_purified": scan.raw.get("Shadow/Purified"),
                     "action": action, "league_tag": tag, "reason": reason,
                     "remaining_tags_to_review": impossible_tags[1:] if action == "untag" else [],
                     "absolute_keep": absolute, "s_rank": s_rank, "issues": issues, "builds": builds})
    assign_slots(rows)
    by_index = {row["index"]: row for row in rows}
    return [by_index[scan.index] for scan in scans]


def validate_batch_tag(batch_tag):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _-]*", batch_tag):
        raise ValueError("Batch tag must be a literal in-game tag name")
    return batch_tag

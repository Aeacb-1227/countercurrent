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
    for values, group in sorted(by_selector.items()):
        wanted = {(r["action"], r["league_tag"]) for r in group}
        if len(wanted) != 1:
            blocked.extend(r["index"] for r in group)
            continue
        action, tag = wanted.pop()
        if action == "untag":
            continue
        dex, cp, hp, atk, defense, stamina = values
        query = f"#{batch_tag}&{dex}&cp{cp}&hp{hp}&{atk}attack&{defense}defense&{stamina}hp"
        searches[(action, tag)].append({"search": query, "indices": [r["index"] for r in group]})
    return {"groups": [{"action": action, "tag": tag, "selectors": items}
                       for (action, tag), items in searches.items()],
            "collision_indices": blocked}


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
    # size and acquisition profiles, even when IVs match.
    raw = scan.raw
    fields = ("Gender", "Quick Move", "Charge Move", "Charge Move 2", "Catch Date",
              "Lucky", "Weight", "Height", "Dust", "Marked for PvP use")
    return (sid, scan.ivs, scan.cp, scan.hp, levels, *(raw.get(key, "") for key in fields))


def is_favorite(scan):
    return scan.raw.get("Favorite", "").casefold() not in {"", "0", "no", "false"}


def nice_cp(cp, league):
    if league == "Great League":
        return {1500: 2, 1499: 1, 1498: 1}.get(cp, 0)
    return 0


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
            record = projections.catalog.species[stats.species_id]
            if league in LEAGUES and record.get("released") is True:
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
    by_index = {row["index"]: row for row in rows}
    return [by_index[scan.index] for scan in scans]


def validate_batch_tag(batch_tag):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _-]*", batch_tag):
        raise ValueError("Batch tag must be a literal in-game tag name")
    return batch_tag

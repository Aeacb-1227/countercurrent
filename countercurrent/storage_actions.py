"""Conservative storage decisions and collision-checked in-game selectors."""
from collections import defaultdict
from dataclasses import asdict
import re

from .pokegenie_storage import LEAGUES
from .rulesets import little_eligible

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
        if (not isinstance(tags, list) or any(tag not in (*LEAGUES, "Little League") for tag in tags)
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
    cap = LEAGUES.get(league)
    if cap is None:
        return 0
    return {cap: 2, cap - 1: 1, cap - 2: 1}.get(cp, 0)


def storage_evidence(row):
    prospects = {}
    reliable = {}
    unknown = set()
    s_ranks = set()
    draws = {}
    for build in row["builds"]:
        if build["stats"] is None:
            continue
        target = build["species_id"], build["league"], build["max_level"]
        if build["s_rank"]:
            s_ranks.add(target)
        if build.get("coverage_missing") or (
                build["matchups"] and tuple(build["scan_levels"]) != row["scan_levels"]):
            unknown.add(target)
        for result in build["matchups"]:
            scope = (*target, result["panel"])
            if result.get("unresolved_cells"):
                unknown.add(target)
            cells = {(scope, tuple(cell)) for cell in result.get("possible_wins", ())}
            prospects.setdefault(scope, set()).update(cells)
            draws.setdefault(scope, set()).update((scope, tuple(cell)) for cell in result.get("possible_draws", ()))
            if result["status"] == "qualified" and tuple(build["scan_levels"]) == row["scan_levels"]:
                reliable.setdefault(scope, set()).update(
                    (scope, tuple(cell)) for cell in result["wins"])
    return prospects, reliable, unknown, s_ranks, draws


def finalize_distinct(scans, rows):
    """Allocate physical copies per scanned form after evolution/cup scoring."""
    grouped = defaultdict(list)
    scans_by_index = {scan.index: scan for scan in scans}
    for row in rows:
        if row["species_id"] is not None and row["action"] != "transfer":
            grouped[row["species_id"]].append(row)
    for group in grouped.values():
        by_projection = {}
        evidence = {}
        for row in group:
            key = id(row["builds"])
            if key not in by_projection:
                by_projection[key] = storage_evidence(row)
            evidence[row["index"]] = by_projection[key]
        for row in group:
            if row["action"] != "keep":
                continue
            possible, reliable, uncertainty, _, _ = evidence[row["index"]]
            if row["issues"]:
                row["reason"] = row["issues"][0]
            elif row["absolute_keep"]:
                row["reason"] = "15/15/15 or 0/0/0 absolute keep"
            elif row["s_rank"] and not reliable:
                row["reason"] = "Protected S-rank; no confirmed league tag"
            elif row["action"] == "keep" and not reliable:
                if uncertainty:
                    row["reason"] = "Incomplete matchup or evolution coverage"
                elif any(possible.values()):
                    row["reason"] = "Some wins, but the reference keeps additional matchups"
                elif possible:
                    row["reason"] = "No wins in tested panels"
                else:
                    row["reason"] = "No legal tested build"

        def verified(row):
            return bool(evidence[row["index"]][1]) and not row["issues"]

        def wins(row):
            return set().union(*evidence[row["index"]][1].values())

        def preference(row):
            reliable = evidence[row["index"]][1]
            s_ranks = evidence[row["index"]][3]
            nice = max((nice_cp(b["stats"]["cp"], b["league"]) for b in row["builds"]
                        if b["stats"] is not None and any(scope[:3] ==
                           (b["species_id"], b["league"], b["max_level"]) for scope in reliable)),
                       default=0)
            return (len(reliable), len(wins(row)),
                    sum(scope[:3] in s_ranks for scope in reliable),
                    tuple(sorted(wins(row))), nice)

        locked = [row for row in group if row["absolute_keep"] or row["s_rank"] or is_favorite(scans_by_index[row["index"]])]
        selected = list(locked)
        qualified = [row for row in group if verified(row)]
        if qualified and not any(verified(row) for row in selected):
            # A qualifying S-rank takes first slot where it has comparable
            # evidence; preserve the wider build when only it serves a scope.
            main = max(qualified, key=preference)
            comparable = [r for r in qualified if evidence[main["index"]][1].keys()
                          <= evidence[r["index"]][1].keys() and any(
                              scope[:3] in evidence[r["index"]][3]
                              for scope in evidence[main["index"]][1])]
            if comparable:
                main = max(comparable, key=preference)
            selected.append(main)
        if selected and len(selected) < 2:
            baseline = set().union(*(wins(row) for row in selected))
            alternatives = [row for row in qualified if row not in selected and wins(row) - baseline]
            if alternatives:
                main_ranks = evidence[selected[0]["index"]][3]

                def secondary_preference(row):
                    repeated_s_rank = bool(main_ranks & evidence[row["index"]][3])
                    return len(wins(row) - baseline), not repeated_s_rank, preference(row)

                selected.append(max(alternatives, key=secondary_preference))
        if not selected and all(row.get("no_battle_loadout") for row in group):
            for row in group:
                row.update(action="transfer", league_tag=None,
                           reason="No battle loadout for any reachable form")
            continue
        if not selected:
            fallback = max(group, key=lambda row: (not row["issues"],
                                                    sum(map(len, evidence[row["index"]][0].values())),
                                                    row["s_rank"], *preference(row)))
            selected.append(fallback)
            if fallback["action"] == "keep":
                fallback["reason"] = "Best available copy; species exclusion is unproven"

        selected_indices = {row["index"] for row in selected}
        peers = [peer for peer in selected if not peer["issues"]]
        covered_ranks = set().union(*(evidence[peer["index"]][3] for peer in peers))
        for row in group:
            if row["index"] in selected_indices:
                if verified(row) and row["action"] == "keep":
                    good_leagues = {scope[1] for scope in evidence[row["index"]][1]}
                    if row["league_tag"] not in good_leagues:
                        row["league_tag"] = max(sorted(good_leagues), key=lambda league:
                            sum(len(value) for scope, value in evidence[row["index"]][1].items()
                                if scope[1] == league))
                    secondary = row is selected[-1] and len(selected) == 2
                    row["tested_slots"] = [
                        {"species_id": form, "league": league, "slot": "secondary" if secondary else "main"}
                        for form, league in sorted({scope[:2] for scope in evidence[row["index"]][1]})
                    ]
                    if not row["absolute_keep"]:
                        row["reason"] = ("Secondary copy adds tested wins" if secondary
                                         else "Preserves species matchup coverage")
                continue
            if row["action"] != "keep" or row["issues"]:
                continue
            possible, _, uncertain, s_ranks, draws = evidence[row["index"]]
            scan = scans_by_index[row["index"]]
            # An older/newer catch can alter Catch Cup access; preserve the
            # candidate if the replacement has different acquisition evidence.
            for target in sorted(uncertain):
                if any(any(b["species_id"] == target[0] and b["league"] == target[1]
                           and b["max_level"] == target[2] and b["stats"] is not None
                           for b in peer["builds"]) and row["ivs"] == peer["ivs"]
                       for peer in peers):
                    uncertain = uncertain - {target}
            uncovered = []
            for scope, cells in possible.items():
                comparable = [peer for peer in peers if
                              scope in evidence[peer["index"]][0] and
                              (scope[3] != "source-catch-1500" or
                               (scan.raw.get("Catch Date") and
                                scans_by_index[peer["index"]].raw.get("Catch Date") ==
                                scan.raw.get("Catch Date")))]
                replacements = set().union(*(evidence[peer["index"]][1].get(scope, set())
                                              for peer in comparable))
                preserved_draws = set().union(*(evidence[peer["index"]][4].get(scope, set())
                                                 for peer in comparable))
                if cells - replacements or draws.get(scope, set()) - (replacements | preserved_draws):
                    uncovered.append(scope)
            if possible and peers and not uncertain and s_ranks <= covered_ranks and not uncovered:
                reason = ("Kept copies cover all tested wins and draws" if any(possible.values())
                          or any(draws.values()) else "No tested wins or draws; species copy retained")
                row.update(action="transfer", league_tag=None, reason=reason)
                row["tested_slots"] = []
            elif uncovered:
                row["reason"] = "Unique or unmatched " + uncovered[0][1] + " coverage"
            elif s_ranks - covered_ranks:
                row["reason"] = "Only retained candidate for an S-rank build"
            elif uncertain:
                target = sorted(uncertain)[0]
                row["reason"] = f"Unresolved {target[1]} evidence for {target[0]}"
            else:
                row["reason"] = "No qualified replacement across the tested formats"
            row["league_tag"] = REVIEW_TAG


def score_builds(builds, matchups):
    qualified = []
    league_fit = set()
    modeled_leagues = {panel.league for panel in matchups.panels}
    for build in builds:
        league, stats, maximum = build["league"], build["stats"], build["max_level"]
        build["matchups"] = []
        build["coverage_missing"] = league not in modeled_leagues
        if stats is None:
            continue
        league_fit.add(league)
        matching_panels = [panel for panel in matchups.panels
                           if panel.league == league and stats.species_id in panel.allowed]
        record = matchups.catalog.species[stats.species_id]
        little_exempt = league == "Little League" and (
            not little_eligible(record) or bool(matching_panels)
        )
        if record.get("released") is False or (
                league == "Little League" and not matching_panels and little_exempt):
            build["s_rank"] = False
            build["coverage_missing"] = False
            build["stats"] = asdict(stats)
            continue
        if not little_exempt and not any(
                stats.level <= panel.max_level for panel in matching_panels):
            build["coverage_missing"] = True
        for panel in matching_panels:
            # A level-50 panel can still evaluate the non-buddy profile.
            if stats.level > panel.max_level:
                continue
            result = matchups.assess(stats, min(maximum, panel.max_level), panel)
            if result is None:
                continue
            build["matchups"].append(result)
            if result["status"] == "qualified":
                score = (len(result["wins"]), len(result["reference_wins"]),
                         build["s_rank"], nice_cp(stats.cp, league))
                qualified.append((score, league, stats.species_id))
        build["stats"] = asdict(stats)

    return qualified, league_fit


def analyze(scans, projections, matchups, tag_map):
    rows = []
    retained = set()
    profile_cache = {}
    for scan in sorted(scans, key=lambda s: (not is_favorite(s), not bool(tag_map.get(s.index)),
                                             not s.absolute_keep, s.index)):
        profile_key = (scan.dex, scan.ivs, scan.cp, scan.hp, scan.levels,
                       *(scan.raw.get(key) for key in ("Name", "Form", "Gender", "Shadow/Purified")))
        if profile_key in profile_cache:
            sid, levels, builds, issues, qualified, league_fit = profile_cache[profile_key]
        else:
            sid, levels, builds, issues = projections.project(scan)
            qualified, league_fit = score_builds(builds, matchups)
            profile_cache[profile_key] = sid, levels, builds, issues, qualified, league_fit
        s_rank = scan.exported_s_rank or any(build["s_rank"] for build in builds)
        tags = tag_map.get(scan.index, ())
        absolute = scan.absolute_keep
        favorite = is_favorite(scan)
        key = equivalent_key(scan, sid, levels)
        duplicate = key in retained
        # An equivalence removal needs resolved level evidence and a retained
        # copy. Incomplete cup evidence cannot establish different-IV dominance.
        if (duplicate and not absolute and not s_rank and not favorite and not issues and not tags
                and scan.raw.get("Catch Date") and scan.raw.get("Quick Move")
                and scan.raw.get("Charge Move")):
            action, tag, reason = "transfer", None, "retained equivalent specimen"
        else:
            retained.add(key)
            impossible_tags = [tag for tag in tags if tag not in league_fit]
            unsupported_tags = []
            if absolute or s_rank:
                for tag in tags:
                    profiles = [build for build in builds if build["league"] == tag and build["stats"]]
                    results = [result for build in profiles for result in build["matchups"]]
                    if (results and not any(build["coverage_missing"] for build in profiles)
                            and all(not result["unresolved_cells"] and not result["possible_wins"]
                                    and not result.get("possible_draws") for result in results)):
                        unsupported_tags.append(tag)
            remove_tags = list(dict.fromkeys([*impossible_tags, *unsupported_tags]))
            if (absolute or s_rank) and remove_tags and not issues:
                action, tag = "untag", remove_tags[0]
                reason = ("Protected copy cannot fit tagged league" if tag in impossible_tags
                          else "Protected copy has no wins in tested panels for this tag")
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
                     "remaining_tags_to_review": remove_tags[1:] if action == "untag" else [],
                     "absolute_keep": absolute, "s_rank": s_rank,
                     "exported_s_rank": scan.exported_s_rank, "issues": issues, "builds": builds,
                     "no_battle_loadout": bool(builds) and not issues and all(
                         not matchups.loadouts(build["species_id"]) for build in builds),
                     "tested_slots": []})
    finalize_distinct(scans, rows)
    by_index = {row["index"]: row for row in rows}
    return [by_index[scan.index] for scan in scans]


def validate_batch_tag(batch_tag):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _-]*", batch_tag):
        raise ValueError("Batch tag must be a literal in-game tag name")
    return batch_tag


def _start_worker(season, specs, as_of, cache_path):
    from .catalog import Catalog
    from .experiment_cache import ExperimentCache
    from .pokegenie_storage import Projections
    from .storage_matchups import Matchups

    global _worker_projections, _worker_matchups
    _worker_projections = Projections(Catalog.pinned(season=season))
    cache = ExperimentCache(cache_path) if cache_path is not None else None
    _worker_matchups = Matchups(_worker_projections, specs, as_of, disk_cache=cache)


def _worker_group(task):
    scans, tags = task
    return analyze(scans, _worker_projections, _worker_matchups, tags)


def analyze_parallel(scans, tags, *, workers, season, specs, as_of, cache_path):
    """Partition physical copy decisions without splitting any species group."""
    from concurrent.futures import ProcessPoolExecutor

    by_dex = defaultdict(list)
    for scan in scans:
        by_dex[scan.dex].append(scan)
    jobs = [(group, {scan.index: tags[scan.index] for scan in group if scan.index in tags})
            for group in by_dex.values()]
    if not jobs:
        return []
    with ProcessPoolExecutor(max_workers=min(workers, len(jobs)), initializer=_start_worker,
                             initargs=(season, specs, as_of, cache_path)) as pool:
        result = {row["index"]: row for group in pool.map(_worker_group, jobs) for row in group}
    return [result[scan.index] for scan in scans]

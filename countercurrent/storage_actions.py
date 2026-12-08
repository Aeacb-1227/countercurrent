"""Conservative storage decisions and collision-checked in-game selectors."""
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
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
    return -abs(cap - cp)


# Standard cost for the 20 paid half-levels from 40 to 50. Discounts
# depend on acquisition modifiers, so use this only as a comparison.
STANDARD_XL_COST = (10,) * 4 + (12,) * 4 + (15,) * 4 + (17,) * 4 + (20,) * 4


@dataclass(frozen=True)
class Investment:
    current: float
    target: float
    buddy: bool

    @property
    def half_levels(self):
        return max(0, int(2 * (self.target - self.current)))

    @property
    def xl(self):
        return sum(STANDARD_XL_COST[max(0, int(2 * (self.current - 40))):
                                    max(0, int(2 * (self.target - 40)))])

    @property
    def cost(self):
        return self.xl, self.half_levels, self.buddy


@dataclass
class CopyEvidence:
    functional: set = field(default_factory=set)
    possible: set = field(default_factory=set)
    strong: set = field(default_factory=set)
    borderline: set = field(default_factory=set)
    unknown: set = field(default_factory=set)
    tested: set = field(default_factory=set)
    fit: set = field(default_factory=set)
    cp_preference: dict = field(default_factory=dict)
    builds: dict = field(default_factory=dict)
    chosen_wins: dict = field(default_factory=dict)
    s_ranks: dict = field(default_factory=dict)
    ambiguous_level: bool = False


def storage_evidence(row):
    evidence = CopyEvidence()
    for build in row["builds"]:
        if build["stats"] is None or build.get("decision_excluded"):
            continue
        target = build["species_id"], build["league"]
        if build.get("coverage_missing"):
            evidence.unknown.add(target)
        if build["matchups"] and tuple(build["scan_levels"]) != row["scan_levels"]:
            evidence.unknown.add(target)
            evidence.ambiguous_level = True
            continue
        if build.get("decision_ineligible"):
            continue
        evidence.fit.add(target)
        for result in build["matchups"]:
            scope = (*target, result["panel"])
            if result.get("unresolved_cells"):
                evidence.unknown.add(target)
                continue
            evidence.tested.add(target)
            wins = set(map(tuple, result.get("wins", ())))
            possible = set(map(tuple, result.get("possible_wins", ())))
            strong = set(map(tuple, result.get("robust_wins", wins)))
            reference = set(map(tuple, result.get("robust_reference_wins",
                                                 result.get("reference_wins", ()))))
            evidence.possible.update((scope, cell) for cell in possible)
            if not strong or reference - wins or result.get("iv_draw_losses"):
                continue
            repeatable = {cell for cell in strong if (*cell[:2], 1 - cell[2]) in strong}
            evidence.borderline.update((scope, cell) for cell in strong - repeatable)
            if "robust_wins" not in result:
                repeatable = strong
            if not repeatable:
                continue
            evidence.functional.add(scope)
            level = build["stats"].get("level", 50)
            buddy = level > 50
            plan = Investment(min(min(row["scan_levels"]), 50), level - int(buddy), buddy)
            rank = (build.get("stat_product_pct") or 99.5) if build["s_rank"] else 0
            if scope[1] in row.get("exported_s_rank_leagues", ()):
                rank = max(rank, 99.5)
            cp = nice_cp(build["stats"]["cp"], target[1])
            if (scope not in evidence.builds or
                    (-len(repeatable), plan.cost, -rank, -cp) <
                    (-len(evidence.chosen_wins[scope]), evidence.builds[scope].cost,
                     -evidence.s_ranks[scope], -evidence.cp_preference[scope])):
                evidence.chosen_wins[scope] = repeatable
                evidence.builds[scope] = plan
                evidence.s_ranks[scope] = rank
                evidence.cp_preference[scope] = cp
    evidence.strong = {(scope, cell) for scope, cells in evidence.chosen_wins.items() for cell in cells}
    return evidence


def finalize_distinct(scans, rows):
    """Keep functional roles and meaningful alternatives per physical form."""
    grouped = defaultdict(list)
    scans_by_index = {scan.index: scan for scan in scans}
    for row in rows:
        if row["species_id"] is not None and row["action"] != "transfer":
            grouped[row["species_id"]].append(row)
    for group in grouped.values():
        profiles = {}
        copies = {}
        for row in group:
            key = id(row["builds"])
            if key not in profiles:
                profiles[key] = storage_evidence(row)
            copies[row["index"]] = profiles[key]

        def evidence(row):
            return copies[row["index"]]

        def preference(row):
            ev = evidence(row)
            roles = {scope[:2] for scope in ev.functional}
            costs = tuple(sorted(plan.cost for plan in ev.builds.values()))
            ready = sum(not plan.half_levels and not plan.buddy and scope[0] == row["species_id"]
                        for scope, plan in ev.builds.items())
            return (len(roles), len(ev.functional), len(ev.strong), tuple(sorted(ev.strong)),
                    ready, sum(rank > 0 for rank in ev.s_ranks.values()), sum(ev.s_ranks.values()),
                    tuple(tuple(-value for value in cost) for cost in costs),
                    sum(ev.cp_preference.values()))

        def locked(row):
            return (row["absolute_keep"] or is_favorite(scans_by_index[row["index"]]) or row["action"] == "untag")

        selected = [row for row in group if locked(row)]
        if not selected and all(row.get("no_battle_loadout") for row in group):
            for row in group:
                row.update(action="transfer", league_tag=None,
                           reason="No battle loadout for any reachable form")
            continue
        usable = [row for row in group if not row["issues"] and evidence(row).functional]
        if not selected and usable:
            selected.append(max(usable, key=preference))
        if not selected:
            selected.append(max(group, key=lambda row: (not row["issues"],
                len(evidence(row).possible), len(evidence(row).tested), row["s_rank"], min(row["scan_levels"], default=0))))

        def coverage(peers):
            functional, playable, tested, fit = set(), set(), set(), set()
            for peer in peers:
                if peer["issues"]:
                    continue
                ev = evidence(peer)
                functional.update(ev.functional)
                playable.update(ev.possible)
                tested.update(ev.tested)
                fit.update(ev.fit)
            return functional, playable, tested, fit

        def contribution(ev, functional, playable):
            missing = ev.functional - functional
            gains = ev.strong - playable
            # Cup and evolution roles count only where a reference-strength
            # copy can fill them. An alternate kit's win alone is insufficient.
            return missing, gains

        if len(selected) < 2:
            functional, playable, _, _ = coverage(selected)
            alternatives = []
            for row in usable:
                if row in selected:
                    continue
                ev = evidence(row)
                missing, gains = contribution(ev, functional, playable)
                if missing or gains:
                    different_league = {scope[1] for scope in missing} - {scope[1] for scope in functional}
                    alternatives.append((len(different_league), len(missing), len(gains),
                                         preference(row), row))
            if alternatives:
                selected.append(max(alternatives, key=lambda item: item[:-1])[-1])

        functional, playable, tested, fit = coverage(selected)
        for row in group:
            if row["action"] != "keep" or row["issues"]:
                if row["issues"] and row["action"] == "keep":
                    row["reason"] = row["issues"][0]
                continue
            ev = evidence(row)
            missing, gains = contribution(ev, functional, playable)
            if row in selected:
                if ev.functional:
                    counts = {}
                    prior = {scope[1] for peer in selected[:selected.index(row)]
                             for scope in evidence(peer).functional}
                    for scope in ev.functional:
                        counts[scope[1]] = counts.get(scope[1], 0) + 1
                    row["league_tag"] = max(sorted(counts), key=lambda league:
                                            (league not in prior, counts[league]))
                    row["reason"] = "Functional copy for " + row["league_tag"]
                    row["tested_slots"] = [
                        {"species_id": sid, "league": league,
                         "slot": "main" if row is selected[0] else "secondary"}
                        for sid, league in sorted({scope[:2] for scope in ev.functional})
                    ]
                else:
                    row["league_tag"] = REVIEW_TAG
                    row["reason"] = ("Absolute IV keep" if row["absolute_keep"] else
                                     "Best available copy; viability unresolved")
            elif missing or gains:
                scope = min(missing or {scope for scope, _ in gains})
                row.update(league_tag=REVIEW_TAG,
                           reason=f"No safe replacement for {scope[0]} in {scope[1]} within two slots")
            elif ev.borderline - playable:
                row.update(league_tag=REVIEW_TAG, reason="Seed-sensitive win without a tested replacement")
            elif ev.ambiguous_level or ev.unknown - tested or ev.fit - fit - ev.tested:
                row.update(league_tag=REVIEW_TAG, reason="Potential league or evolution role lacks a tested replacement")
            elif not ev.tested and not tested:
                row.update(league_tag=REVIEW_TAG, reason="No resolved comparison to a retained copy")
            else:
                # An evolved build can share the role, but it is not a ready
                # replacement until its required evolution is actually made.
                ready = {scope for scope, plan in ev.builds.items()
                         if plan.half_levels == 0 and not plan.buddy and scope[0] == row["species_id"]}
                pending = []
                for scope in sorted(ready):
                    candidates = [peer for peer in selected if not peer["issues"]
                                  and scope in evidence(peer).builds]
                    if any(not evidence(peer).builds[scope].half_levels
                           and not evidence(peer).builds[scope].buddy
                           and scope[0] == peer["species_id"] for peer in candidates):
                        continue
                    if candidates:
                        peer = min(candidates, key=lambda item: evidence(item).builds[scope].cost)
                        plan = evidence(peer).builds[scope]
                        pending.append((plan.cost, scope, peer, plan))
                if pending:
                    steps = {}
                    for _, scope, peer, plan in sorted(pending, key=lambda item: item[:2]):
                        target = scope[0].replace("_", " ")
                        evolution = f" as {target}" if scope[0] != peer["species_id"] else ""
                        buddy = " + Best Buddy" if plan.buddy else ""
                        xl = f", {plan.xl} standard XL" if plan.xl else ""
                        step = f"row {peer['index']}{evolution} at L{plan.target:g}{buddy} ({scope[1]}{xl})"
                        steps[step] = None
                    row.update(action="conditional_keep", league_tag=pending[0][1][1],
                               reason="Transfer after building " + " and ".join(steps))
                else:
                    row.update(action="transfer", league_tag=None,
                               reason="Retained copy fills the role without a meaningful loss")


def score_builds(builds, matchups):
    qualified = []
    league_fit = set()
    modeled_leagues = {panel.league for panel in matchups.panels}
    for build in builds:
        league, stats, maximum = build["league"], build["stats"], build["max_level"]
        build["matchups"] = []
        if league in matchups.excluded_leagues:
            build["decision_excluded"] = True
            if stats is not None:
                build["stats"] = asdict(stats)
            continue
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
            build["decision_ineligible"] = True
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
                                             not s.absolute_keep, not s.exported_s_rank, s.index)):
        profile_key = (scan.dex, scan.ivs, scan.cp, scan.hp, scan.levels,
                       *(scan.raw.get(key) for key in ("Name", "Form", "Gender", "Shadow/Purified")))
        if profile_key in profile_cache:
            sid, levels, builds, issues, qualified, league_fit = profile_cache[profile_key]
        else:
            sid, levels, builds, issues = projections.project(scan)
            qualified, league_fit = score_builds(builds, matchups)
            profile_cache[profile_key] = sid, levels, builds, issues, qualified, league_fit
        s_rank = scan.exported_s_rank or any(build["s_rank"] and not build.get("decision_excluded")
                                             for build in builds)
        tags = [tag for tag in tag_map.get(scan.index, ()) if tag not in matchups.excluded_leagues]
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
            unsupported_tags = []
            if absolute or favorite:
                for tag in tags:
                    profiles = [build for build in builds if build["league"] == tag and build["stats"]]
                    results = [result for build in profiles for result in build["matchups"]]
                    if (results and not any(build["coverage_missing"] for build in profiles)
                            and all(not result["unresolved_cells"] and not result["possible_wins"]
                                    and not result.get("possible_draws") for result in results)):
                        unsupported_tags.append(tag)
            remove_tags = list(dict.fromkeys([*impossible_tags, *unsupported_tags]))
            if (absolute or favorite) and remove_tags and not issues:
                action, tag = "untag", remove_tags[0]
                reason = ("Protected copy cannot fit tagged league" if tag in impossible_tags
                          else "Protected copy has no wins in tested panels for this tag")
            elif qualified and not issues:
                _, tag, target = max(qualified)
                action, reason = "keep", f"qualified in supplied matchups as {target}"
            else:
                action, tag = "keep", REVIEW_TAG
                reason = "absolute keep" if absolute else "incomplete or borderline PvP evidence"
        rows.append({"index": scan.index, "name": scan.raw["Name"], "form": scan.raw.get("Form"),
                     "dex": scan.dex, "gender": scan.raw.get("Gender"), "cp": scan.cp, "hp": scan.hp,
                     "ivs": scan.ivs, "species_id": sid, "scan_levels": levels,
                     "shadow_or_purified": scan.raw.get("Shadow/Purified"),
                     "action": action, "league_tag": tag, "reason": reason,
                     "remaining_tags_to_review": remove_tags[1:] if action == "untag" else [],
                     "absolute_keep": absolute, "s_rank": s_rank,
                     "exported_s_rank": scan.exported_s_rank,
                     "exported_s_rank_leagues": sorted(scan.exported_s_rank_leagues), "issues": issues, "builds": builds,
                     "no_battle_loadout": bool(builds) and not issues and all(
                         not matchups.loadouts(build["species_id"]) for build in builds),
                     "tested_slots": []})
    finalize_distinct(scans, rows)
    by_scan = {scan.index: scan for scan in scans}
    for row in rows:
        row["borderline"] = (row["action"] == "keep" and row["league_tag"] == REVIEW_TAG
                             and not row["absolute_keep"] and not is_favorite(by_scan[row["index"]]))
    by_index = {row["index"]: row for row in rows}
    return [by_index[scan.index] for scan in scans]


def compact_decisions(rows):
    """Return copyable summary, immediate transfers and conditional holds."""
    counts = Counter("borderline" if row.get("borderline") else row["action"] for row in rows)
    labels = ("keep", "transfer", "conditional_keep", "borderline")
    summary = [f"Rows: {len(rows)}", *(f"{label.replace('_', ' ')}: {counts[label]}"
                                      for label in labels)]
    if counts["untag"]:
        summary.append(f"untag: {counts['untag']}")
    transfers, conditional = [], []
    for row in rows:
        action = row["action"]
        if action not in {"transfer", "conditional_keep"}:
            continue
        name = row["name"]
        if row.get("form") and row["form"].casefold() != "normal":
            name += f" ({row['form']})"
        status = {"1": "Shadow", "shadow": "Shadow", "2": "Purified", "purified": "Purified"}
        modifier = status.get((row.get("shadow_or_purified") or "").casefold())
        if modifier and modifier.casefold() not in name.casefold():
            name += f" ({modifier})"
        ivs = "/".join(map(str, row["ivs"]))
        line = f"{row['index']} | {name} | {row['cp']} CP | {ivs} | {row['reason']}"
        (transfers if action == "transfer" else conditional).append(line)
    return "\n".join(summary), "\n".join(transfers) or "None", "\n".join(conditional) or "None"


def validate_batch_tag(batch_tag):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _-]*", batch_tag):
        raise ValueError("Batch tag must be a literal in-game tag name")
    return batch_tag


def _start_worker(season, specs, as_of, cache_path, excluded_leagues):
    from .catalog import Catalog
    from .experiment_cache import ExperimentCache
    from .pokegenie_storage import Projections
    from .storage_matchups import Matchups

    global _worker_projections, _worker_matchups
    _worker_projections = Projections(Catalog.pinned(season=season))
    cache = ExperimentCache(cache_path) if cache_path is not None else None
    _worker_matchups = Matchups(_worker_projections, specs, as_of, disk_cache=cache, excluded_leagues=excluded_leagues)


def _worker_group(task):
    scans, tags = task
    return analyze(scans, _worker_projections, _worker_matchups, tags)


def analyze_parallel(scans, tags, *, workers, season, specs, as_of, cache_path, excluded_leagues=()):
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
                             initargs=(season, specs, as_of, cache_path, excluded_leagues)) as pool:
        result = {row["index"]: row for group in pool.map(_worker_group, jobs) for row in group}
    return [result[scan.index] for scan in scans]

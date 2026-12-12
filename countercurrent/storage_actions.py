"""Conservative storage decisions and collision-checked in-game selectors."""
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from decimal import Decimal
import re

from .pokegenie_storage import LEAGUES, normalized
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


PVP_LEAGUES = ("Great League", "Ultra League", "Little League", "Master League")


def league_tiebreak(scan, levels, league):
    rank = scan.rank_percent(league)
    current = min((min(level, 50) for level in levels), default=0)
    xl_spent = sum(STANDARD_XL_COST[:max(0, int(2 * (current - 40)))])
    return rank if rank is not None else -1, current, xl_spent, nice_cp(scan.cp, league)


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
        if target[1] == "Master League" and min(row["ivs"]) < 14:
            continue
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
            if not strong or reference - wins:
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

        def locked(row):
            return (row["absolute_keep"] or is_favorite(scans_by_index[row["index"]]) or row["action"] == "untag")

        def stable_key(row, league):
            scan = scans_by_index[row["index"]]
            # Index breaks an exact observational tie only. CSV traversal
            # order never determines which physical copy is selected.
            index = -int(scan.index) if scan.index.isdecimal() else 0
            return league_tiebreak(scan, row["scan_levels"], league), scan.ivs, index, scan.index

        def league_scopes(items, league):
            return {scope for scope in items if scope[1] == league}

        def advantage(left, right, league, *, open_only=False, form=None):
            a, b = evidence(left), evidence(right)
            role = {scope[:2] for scope in b.functional}
            scopes = league_scopes(a.functional, league)
            if form is not None:
                scopes = {scope for scope in scopes if scope[0] == form}
            if open_only:
                scopes = {scope for scope in scopes if scope[2].startswith("ordinary_")}
            return ({scope for scope in scopes if scope[:2] not in role},
                    {(scope, cell) for scope, cell in a.strong - b.possible if scope in scopes})

        def preferred(candidates, league, *, open_only=False, form=None, compare=None):
            if compare is None:
                def compare(left, right):
                    return bool(advantage(left, right, league, open_only=open_only, form=form)[1])
            ordered = sorted(candidates, key=lambda row: stable_key(row, league), reverse=True)
            for row in ordered:
                if not any(compare(peer, row) and not compare(row, peer) for peer in ordered):
                    return row
            return ordered[0]

        selected = sorted((row for row in group if locked(row)), key=lambda row: row["index"])
        usable = [row for row in group if not row["issues"] and evidence(row).functional]
        primary_league = next((league for league in PVP_LEAGUES
                               if any(league_scopes(evidence(row).functional, league) for row in usable)),
                              "Great League")
        selected_leagues = {}
        if not selected and usable:
            contenders = [row for row in usable if league_scopes(evidence(row).functional, primary_league)]
            open_contenders = [row for row in contenders if any(scope[2].startswith("ordinary_")
                               for scope in league_scopes(evidence(row).functional, primary_league))]
            primary = preferred(open_contenders or contenders, primary_league,
                                open_only=bool(open_contenders))
            selected.append(primary)
            selected_leagues[primary["index"]] = primary_league
        if not selected:
            selected.append(max(group, key=lambda row: (not row["issues"],
                len(evidence(row).tested), len(evidence(row).possible), stable_key(row, primary_league))))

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
            covered_roles = {scope[:2] for scope in functional}
            missing = {scope for scope in ev.functional if scope[:2] not in covered_roles}
            gains = ev.strong - playable
            # Cup and evolution roles count only where a reference-strength
            # copy can fill them. An alternate kit's win alone is insufficient.
            return missing, gains

        if len(selected) < 2:
            functional, playable, _, _ = coverage(selected)
            covered_leagues = {scope[1] for scope in functional}
            alternatives = defaultdict(list)
            for row in usable:
                if row in selected:
                    continue
                missing, gains = contribution(evidence(row), functional, playable)
                for league in {scope[1] for scope in missing} | {scope[1] for scope, _ in gains}:
                    alternatives[league].append(row)
            if alternatives:
                league = min(alternatives, key=lambda item: (item in covered_leagues, PVP_LEAGUES.index(item)))
                def adds_secondary_value(left, right):
                    a, b = evidence(left), evidence(right)
                    left_roles, left_wins = contribution(a, functional, playable)
                    right_roles, _ = contribution(b, functional, playable)
                    return (bool({scope[:2] for scope in left_roles if scope[1] == league}
                                 - {scope[:2] for scope in right_roles if scope[1] == league})
                            or any(scope[1] == league for scope, _ in left_wins - b.possible))

                second = preferred(alternatives[league], league, compare=adds_secondary_value)
                selected.append(second)
                selected_leagues[second["index"]] = league

        # Identical acquisitions can be collapsed even without a modeled
        # win. Keep a deterministic representative if the group is on hold.
        duplicates = defaultdict(list)
        for row in group:
            scan = scans_by_index[row["index"]]
            if not row["issues"] and all(scan.raw.get(field) for field in
                                         ("Catch Date", "Quick Move", "Charge Move")):
                duplicates[equivalent_key(scan, row["species_id"], row["scan_levels"])].append(row)
        equivalent_peers = {}
        for copies_with_same_acquisition in duplicates.values():
            if len(copies_with_same_acquisition) > 1:
                preferred_copy = max(copies_with_same_acquisition, key=lambda row:
                                     (row in selected, stable_key(row, primary_league)))
                equivalent_peers.update((row["index"], preferred_copy)
                                        for row in copies_with_same_acquisition if row is not preferred_copy)

        functional, playable, tested, fit = coverage(selected)
        for row in group:
            if row["action"] != "keep" or row["issues"]:
                if row["issues"] and row["action"] == "keep":
                    row["reason"] = row["issues"][0]
                continue
            ev = evidence(row)
            missing, gains = contribution(ev, functional, playable)
            if row in selected:
                row["_selection_order"] = selected.index(row)
                if locked(row) and row is not selected[0]:
                    others = coverage([peer for peer in selected if peer is not row])
                    if not any(contribution(ev, *others[:2])):
                        hold_copy(row, "Protected extra without a distinct tested role")
                        continue
                if ev.functional:
                    counts = {}
                    prior = {scope[1] for peer in selected[:selected.index(row)]
                             for scope in evidence(peer).functional}
                    for scope in ev.functional:
                        counts[scope[1]] = counts.get(scope[1], 0) + 1
                    row["league_tag"] = selected_leagues.get(row["index"]) or max(
                        sorted(counts), key=lambda league: (league not in prior, counts[league]))
                    row["reason"] = "Functional copy for " + row["league_tag"]
                    if row is not selected[0] and not locked(row):
                        other_functional, other_playable, _, _ = coverage(
                            [peer for peer in selected if peer is not row])
                        other_roles, other_wins = contribution(ev, other_functional, other_playable)
                        distinct = other_roles | {scope for scope, _ in other_wins}
                        in_league = {scope for scope in distinct if scope[1] == row["league_tag"]}
                        if in_league:
                            form, _, panel = min(in_league)
                            row["reason"] = f"Distinct role for {form.replace('_', ' ')} in {panel}"
                    row["tested_slots"] = [
                        {"species_id": sid, "league": league,
                         "slot": "main" if row is selected[0] else "secondary"}
                        for sid, league in sorted({scope[:2] for scope in ev.functional})
                    ]
                else:
                    row["league_tag"] = REVIEW_TAG
                    row["reason"] = ("Absolute IV keep" if row["absolute_keep"] else
                                     "Best available copy; viability unresolved")
            elif row["index"] in equivalent_peers:
                row.update(action="transfer", league_tag=None, reason="Equivalent copy")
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
                               reason="Transfer after building " + " and ".join(steps),
                               replacements=[{"index": peer["index"], "target": plan.target,
                                              "form": scope[0], "league": scope[1],
                                              "buddy": plan.buddy, "xl": plan.xl}
                                             for _, scope, peer, plan in pending])
                else:
                    row.update(action="transfer", league_tag=None,
                               reason="Retained copy fills the role without a meaningful loss")

        for row in group:
            if row["action"] not in {"transfer", "conditional_keep"}:
                continue
            ev = evidence(row)
            for peer in selected:
                league = peer["league_tag"]
                if peer["action"] != "keep" or league not in PVP_LEAGUES:
                    continue
                shared = ev.functional & evidence(peer).functional
                wins = ev.strong - evidence(peer).possible
                winning_scope = next((scope for scope, _ in sorted(wins)
                                  if scope in shared and scope[1] == league), None)
                if winning_scope:
                    target, _, panel = winning_scope
                    hold_copy(row, f"Repeatable meaningful win over assigned {league} copy "
                                   f"as {target.replace('_', ' ')} in {panel}")
                    break
            if row["action"] != "transfer":
                continue
            roles = {scope[:2] for scope in ev.functional}
            exact = equivalent_peers.get(row["index"])
            checks = []
            for form, league in sorted(roles or {(None, primary_league)}):
                candidates = [peer for peer in selected if peer["action"] == "keep"
                              and not peer["issues"] and (form is None or any(
                                  scope[:2] == (form, league) for scope in evidence(peer).functional))]
                if exact is not None and exact["action"] == "keep":
                    candidates = [exact]
                if not candidates:
                    hold_copy(row, f"No verified replacement for {league}")
                    break
                peer = preferred(candidates, league, form=form)
                checks.append({"form": form, "league": league, "replacement_index": peer["index"]})
            row["transfer_audit"] = checks
            if row["action"] == "transfer" and checks:
                replacements = dict.fromkeys(
                    f"{copy_label(scans_by_index[check['replacement_index']])} for {check['league']}"
                    for check in checks)
                row["reason"] = "no uncovered repeatable role, retained " + ", ".join(replacements)
                if exact is not None and exact["action"] == "keep":
                    row["reason"] = f"same acquisition profile as {copy_label(scans_by_index[exact['index']])}"

    audit_retention(scans, rows)
    flag_david_decisions(scans, rows)


RANKED_LEAGUES = ("Great League", "Ultra League", "Little League")


def flag_david_decisions(scans, rows):
    """Defer competing S-ranks and ambiguous near-threshold labels."""
    threshold, near = Decimal("99.5"), Decimal("99.4")
    by_index = {scan.index: scan for scan in scans}
    notes = defaultdict(lambda: defaultdict(list))
    contenders = defaultdict(list)
    metrics = {}
    for row in rows:
        scan = by_index[row["index"]]
        index = scan.index
        builds = defaultdict(dict)
        for build in row["builds"]:
            product = build.get("stat_product_pct")
            if product is None or build.get("decision_ineligible") or build.get("decision_excluded"):
                continue
            targets = builds[build["league"]]
            target = build["species_id"]
            targets[target] = max(targets.get(target, 0), product)
        s_ranks = scan.exported_s_rank_leagues
        form_key = row["species_id"] or (scan.dex, scan.raw.get("Form"))
        for league, suffix in (*zip(RANKED_LEAGUES, "GUL", strict=True), ("Master League", None)):
            rank = scan.rank_percent(league)
            product = scan.league_percent("Stat Product", suffix)
            metrics[index, league] = {
                "league": league, "rank": scan.raw.get(f"Rank % ({suffix})", ""),
                "stat_product": scan.raw.get(f"Stat Product ({suffix})", ""),
            }
            score = max(rank or 0, product or 0)
            projected = max(builds[league].values(), default=0)
            if score >= threshold or projected >= 99.5:
                contenders[form_key, scan.raw.get("Shadow/Purified"), league].append(row)
            if score < near and projected < 99.5:
                continue
            if suffix is None:
                metrics[index, league]["stat_product"] = f"{projected:.2f}% (modeled)"
            reasons = notes[index][league]
            if suffix is not None and score < threshold and projected >= 99.5 and builds[league]:
                target = max(builds[league], key=builds[league].get).replace("_", " ")
                reasons.append(f"Modeled stat product reaches {projected:.2f}% as {target}")
            if rank is not None and product is not None and (rank >= threshold) != (product >= threshold):
                reasons.append("Rank % and stat product fall on opposite sides of 99.5%")
            stronger = [other for other in RANKED_LEAGUES if other != league
                        and other in s_ranks]
            if near <= score < threshold and stronger:
                reasons.append("Below S-rank here and S-rank in " + ", ".join(stronger))
            targets = builds[league]
            own = targets.get(row["species_id"])
            evolved = {target: pct for target, pct in targets.items() if target != row["species_id"]}
            qualifies_after = any(pct >= 99.5 for pct in evolved.values())
            if own is not None and own < 99.5 and qualifies_after:
                target, pct = max(evolved.items(), key=lambda pair: pair[1])
                reasons.append(f"S-rank only after evolving to {target.replace('_', ' ')} ({pct:.2f}% vs {own:.2f}% as scanned)")
            elif own is not None and own >= 99.5 and evolved and not qualifies_after:
                reasons.append(f"S-rank as scanned ({own:.2f}%) and below threshold after evolving")
            elif score >= threshold and own is not None and own < 99.5 and not qualifies_after:
                reasons.append(f"Export crosses 99.5% but modeled stat product peaks at {max(targets.values()):.2f}%")
            ranked_name = scan.raw.get(f"Name ({suffix})", "")
            if score >= threshold and ranked_name and normalized(ranked_name) != normalized(scan.raw["Name"]):
                reasons.append(f"Poké Genie ranks this as {ranked_name}")
    for (_, _, league), copies in contenders.items():
        if len(copies) < 2:
            continue
        for row in copies:
            notes[row["index"]][league].append(
                f"One of {len(copies)} S-rank copies of this form in {league}; choose the slots")

    deferred = {}
    for row in rows:
        index = row["index"]
        details = [{**metrics[index, league], "note": ". ".join(reasons)}
                   for league, reasons in notes[index].items() if reasons]
        if details:
            hold_copy(row, "David decides")
            row["david_decides"] = details
            row["borderline"] = False
            deferred[index] = row
    for row in rows:
        pending = (row["action"] == "conditional_keep" and any(
            peer["index"] in deferred for peer in row["replacements"]))
        audited = (row["action"] == "transfer" and any(
            peer["replacement_index"] in deferred for peer in row.get("transfer_audit", ())))
        if pending or audited:
            hold_copy(row, "Wait for David to choose the replacement")
            row["borderline"] = True


def audit_retention(scans, rows):
    """Apply source-rank protections to every decision, including duplicates."""
    by_index = {scan.index: scan for scan in scans}
    groups = defaultdict(list)
    for row in rows:
        scan = by_index[row["index"]]
        if row["species_id"] is not None:
            groups[row["species_id"], scan.raw.get("Shadow/Purified")].append(row)
        elif row.get("issues"):
            hold_copy(row, row["issues"][0])
        if row["action"] in {"transfer", "conditional_keep"}:
            leagues = scan.exported_s_rank_leagues
            if scan.absolute_keep or leagues or row.get("s_rank"):
                reason = ("Protected IVs" if scan.absolute_keep else
                          "S-rank protection in " + ", ".join(sorted(leagues)) if leagues else
                          "Projected S-rank protection")
                hold_copy(row, reason)

    for group in groups.values():
        assigned = defaultdict(list)
        for row in group:
            if row["action"] == "keep" and row["league_tag"] in PVP_LEAGUES:
                assigned[row["league_tag"]].append(row)
            row["tested_slots"] = []
        for league, peers in assigned.items():
            peers.sort(key=lambda row: row.get("_selection_order", 0))
            for slot, peer in zip(("main", "secondary"), peers):
                peer["tested_slots"] = [{"species_id": peer["species_id"], "league": league,
                                         "slot": slot}]
            for peer in peers[2:]:
                hold_copy(peer, f"Protected extra; both {league} slots are filled")

        for row in group:
            if row["action"] not in {"transfer", "conditional_keep"}:
                continue
            scan = by_index[row["index"]]
            for league in RANKED_LEAGUES:
                rank = scan.rank_percent(league)
                if rank is None:
                    continue
                peers = [peer for peer in group if peer is not row
                         and peer["action"] in {"keep", "conditional_keep", "untag"}]
                assigned_ranks = [by_index[peer["index"]].rank_percent(league) for peer in peers
                                  if peer["league_tag"] == league and peer["action"] == "keep"]
                assigned_ranks = [value for value in assigned_ranks if value is not None]
                retained_ranks = [by_index[peer["index"]].rank_percent(league) for peer in peers]
                retained_ranks = [value for value in retained_ranks if value is not None]
                lower = next((value for value in assigned_ranks if rank > value), None)
                if lower is not None:
                    hold_copy(row, f"{league} rank {rank}% exceeds an assigned copy at {lower}%")
                    break
                if not retained_ranks or rank > max(retained_ranks):
                    hold_copy(row, f"{league} rank {rank}% has no equally ranked retained copy")
                    break

    for row in rows:
        row.pop("_selection_order", None)
        row["borderline"] = row["action"] == "keep" and row["league_tag"] == REVIEW_TAG
        leagues = by_index[row["index"]].exported_s_rank_leagues
        if row["borderline"] and leagues and not row["reason"].startswith("S-rank protection"):
            row["reason"] = "S-rank protection in " + ", ".join(sorted(leagues)) + " (" + row["reason"] + ")"


def hold_copy(row, reason):
    row.update(action="keep", league_tag=REVIEW_TAG, reason=reason, tested_slots=[])
    row.pop("replacements", None)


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
                     "exported_ranks": exported_ranks(scan),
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
    by_index = {row["index"]: row for row in rows}
    return [by_index[scan.index] for scan in scans]


def exported_ranks(scan):
    return {league: scan.raw.get(f"Rank % ({suffix})", "")
            for league, suffix in zip(RANKED_LEAGUES, "GUL", strict=True)}


def scan_identity(scan):
    return {"name": scan.raw["Name"], "form": scan.raw.get("Form"), "dex": scan.dex,
            "shadow_or_purified": scan.raw.get("Shadow/Purified"), "cp": scan.cp,
            "ivs": scan.ivs, "exported_ranks": exported_ranks(scan)}


def grouped_decisions(scans, rows):
    """Render one verified decision per input scan, including every review hold."""
    input_by_index = {scan.index: scan for scan in scans}
    decisions = {row["index"]: row for row in rows}
    if len(decisions) != len(rows) or decisions.keys() != input_by_index.keys():
        raise ValueError("Decision rows do not match the export")
    lines = defaultdict(list)
    david = defaultdict(list)
    counts = Counter()
    for scan in scans:
        row = decisions[scan.index]
        actual = scan_identity(scan)
        if any((tuple(row["ivs"]) if key == "ivs" else row.get(key)) != value
               for key, value in actual.items()):
            raise ValueError("Decision identity or league ranks do not match the export")
        name = actual["name"]
        form = actual["form"]
        if form and form.casefold() != "normal":
            name += f" ({form})"
        status = {"1": "Shadow", "2": "Purified"}.get(actual["shadow_or_purified"],
                                                       actual["shadow_or_purified"])
        if status and status.casefold() not in {"0", "normal", "none"} and status.casefold() not in name.casefold():
            name += f" ({status})"
        label = copy_label(scan)
        action, league, reason = row["action"], row["league_tag"], row["reason"]
        if row.get("david_decides"):
            if action != "keep":
                raise ValueError("David decides copy must be retained")
            details = " | ".join(
                f"{detail['league']}, Rank % {detail['rank'] or '—'}, "
                f"stat product {detail['stat_product'] or '—'}: {detail['note']}"
                for detail in row["david_decides"])
            david[name].append(f"keep {label} [{details}]")
            counts["David decides"] += 1
            continue
        if action == "transfer":
            if scan.absolute_keep or scan.exported_s_rank or row.get("s_rank"):
                raise ValueError("Protected copy marked for transfer")
            text = f"transfer {label} unless you have a reason to keep it ({reason})"
        elif action == "conditional_keep":
            steps = {}
            for replacement in row["replacements"]:
                peer = input_by_index[replacement["index"]]
                if decisions[peer.index]["action"] != "keep":
                    raise ValueError("Conditional replacement is not retained")
                form = replacement["form"].replace("_", " ")
                buddy = " + Best Buddy" if replacement["buddy"] else ""
                step = (f"{copy_label(peer)} is built as {form} at L{replacement['target']:g}{buddy}"
                        f" for {replacement['league']}")
                steps[step] = None
            text = f"keep {label} until " + " and ".join(steps)
        elif action == "keep" and league == REVIEW_TAG:
            action, text = "hold", f"hold {label} for {reason}"
        elif action == "keep":
            text = f"keep {label} for {league}"
            if reason != f"Functional copy for {league}":
                text += f" ({reason})"
        elif action == "untag":
            text = f"untag {label} from {league} ({reason})"
        else:
            raise ValueError("Unknown storage decision")
        counts[action] += 1
        lines[name].append(text)
    labels = ("keep", "transfer", "conditional_keep", "hold", "David decides")
    summary = ", ".join(f"{counts[label]} {label.replace('_', ' ')}" for label in labels)
    if counts["untag"]:
        summary += f", {counts['untag']} untag"
    blocks = [summary, "\n".join(f"{name}: " + "; ".join(lines[name])
                                 for name in sorted(lines, key=str.casefold))]
    if david:
        blocks.append("David decides\n" + "\n".join(
            f"{name}: " + "; ".join(david[name]) for name in sorted(david, key=str.casefold)))
    return "\n\n".join(blocks) + "\n"


def copy_label(scan):
    return f"{'/'.join(map(str, scan.ivs))} ({scan.cp} CP)"


def compact_decisions(rows):
    """Return copyable summary, immediate transfers and conditional holds."""
    counts = Counter("David decides" if row.get("david_decides") else
                     "borderline" if row.get("borderline") else row["action"] for row in rows)
    labels = ("keep", "transfer", "conditional_keep", "borderline", "David decides")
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

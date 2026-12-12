"""Compare owned builds on neutral-stage damage, CMP and fixed-policy fights."""
from collections import defaultdict
import csv
from dataclasses import asdict
from functools import cache, lru_cache
from math import ceil

from research_engine.battle_state_core import Move, SpecialMechanicRequired, ordinary_damage

from .catalog import BattleStats
from .experiment_cache import digest
from .matchup_ivs import _fighter, opponent_scenarios
from .pokegenie_storage import LEAGUES, scan_gender
from .rulesets import little_eligible
from .storage_actions import copy_label, exported_ranks, is_favorite
from .storage_panels import LITTLE, MASTER, ROOT, read_json

CAPS = {**{k: v for k, v in LEAGUES.items() if v}, "Little League": 500}
SUFFIXES = dict(zip(CAPS, "GUL", strict=True))
USAGE = ROOT / "data/meta/2026-11-06-public-usage-snapshot.csv"


def stat_letter(value):
    if value is None:
        return "—"
    return next(letter for floor, letter in ((99.5, "S"), (98, "A"), (95, "B"), (90, "C"), (0, "D"))
                if value >= floor)


def rank_grade(missed, total):
    if not total:
        return "—"
    if not missed:
        return "S"
    share = missed / total
    return "A" if share <= .02 else "B" if share <= .08 else "C" if share <= .20 else "D"


def lagging(candidate, reference):
    """Every metric is signed so higher means stronger."""
    return tuple(key for key, value in reference.items() if candidate.get(key, -float("inf")) < value)


class PointCheck:
    def __init__(self, matchups):
        self.matchups = matchups
        self.projections = matchups.projections
        self.catalog = matchups.catalog
        self.kits = defaultdict(list)
        self.opponent_kits = defaultdict(dict)
        for panel in matchups.panels:
            for stats, fast, charges in panel.opponents:
                kit = fast, charges
                self.add_kit(stats.species_id, kit)
                self.opponent_kits[panel.league].setdefault((stats.species_id, kit), stats)
        for row in read_json(MASTER):
            sid = row["speciesId"]
            if row.get("moveset") and sid in self.catalog.species:
                fast, *charged = row["moveset"]
                self.add_kit(sid, (fast, tuple(charged)))
        if matchups.as_of.isoformat() >= "2026-11-06":
            top = defaultdict(dict)
            with USAGE.open(newline="", encoding="utf-8") as stream:
                for row in csv.DictReader(stream):
                    league = row["league"].title() + " League"
                    if league in CAPS and row["section"] in {"meta", "most_used"}:
                        try:
                            value = float(row["value"].removesuffix("%"))
                        except ValueError:
                            continue
                        sid = row["pokemon"]
                        top[league][sid] = max(value, top[league].get(sid, 0))
            for league, usage in top.items():
                for sid in sorted(usage, key=lambda sid: (-usage[sid], sid))[:20]:
                    for kit in self.kits[sid]:
                        self.opponent_kits[league].setdefault((sid, kit), None)
        for scenario in read_json(LITTLE)["request"]["experiment"]["scenarios"]:
            for row in scenario["team"]:
                sid = row["species_id"]
                kit = row["fast_move"], tuple(row["charged_moves"])
                self.add_kit(sid, kit)
                if kit in self.kits[sid]:
                    self.opponent_kits["Little League"].setdefault((sid, kit), None)

    def add_kit(self, sid, kit):
        if sid not in self.catalog.species or kit in self.kits[sid]:
            return
        record = self.catalog.species[sid]
        fast, charges = kit
        if fast in record["fastMoves"] and charges and set(charges) <= set(record["chargedMoves"]):
            self.kits[sid].append(kit)

    @cache
    def move(self, name):
        return Move.from_gm(self.catalog.moves[name])

    @cache
    def spreads(self, sid, league, maximum=50, *, attack_bands=0):
        disk = self.matchups.disk_cache
        key = digest({"kind": "owned-points-opponents-v1", "source": self.matchups.cache_dependencies,
                      "sid": sid, "league": league, "maximum": maximum, "attack_bands": attack_bands})
        saved = disk.get(key) if disk is not None else None
        if saved is not None:
            return tuple((label, BattleStats(**{**item, "ivs": tuple(item["ivs"])}))
                         for label, item in saved["spreads"])
        scenarios = opponent_scenarios(self.catalog.species[sid], self.projections.cpms,
                                       cap=CAPS[league], max_level=maximum, attack_bands=attack_bands)
        spreads = tuple((scenario.profile, scenario.stats) for scenario in scenarios)
        if disk is not None:
            disk.put(key, {"spreads": [(label, asdict(stats)) for label, stats in spreads]})
        return spreads

    @cache
    def opponents(self, league):
        selected = {}
        for (sid, kit), published in self.opponent_kits[league].items():
            for profile, stats in ((*self.spreads(sid, league), ("panel", published))
                                   if published else self.spreads(sid, league)):
                selected.setdefault((stats, kit), profile)
        return tuple((profile, stats, kit) for (stats, kit), profile in selected.items())

    @lru_cache(maxsize=48)
    def static(self, stats, league):
        sid = stats.species_id
        kits = self.kits[sid]
        own_moves = sorted({move for fast, charges in kits for move in (fast, *charges)})
        if not kits:
            return {}, {}, False
        own = _fighter(self.catalog.species[sid], stats)
        points, raw = {}, {}
        complete = True
        for index, (profile, other, (fast, charges)) in enumerate(self.opponents(league)):
            foe = _fighter(self.catalog.species[other.species_id], other)
            points[index, "CMP", ""] = (stats.attack > other.attack) - (stats.attack < other.attack)
            for direction, names, attacker, defender in (
                ("attack", own_moves, own, foe), ("bulk", (fast, *charges), foe, own)
            ):
                for name in names:
                    move = self.move(name)
                    if move.damage_method or move.is_mega_move or move.power <= 0:
                        complete = False
                        continue
                    damage = ordinary_damage(attacker, defender, move)
                    sign = -1 if direction == "attack" else 1
                    key = index, direction, name
                    points[key] = ceil(defender.hp / damage) * sign
                    raw[key] = damage
        return points, raw, complete and bool(points)

    @lru_cache(maxsize=4096)
    def duel_points(self, stats, league, foes):
        disk = self.matchups.disk_cache
        kit = self.kits[stats.species_id][0]
        opponents = self.opponents(league)
        key = digest({"kind": "owned-points-duels-v2", "source": self.matchups.cache_dependencies,
                      "stats": asdict(stats), "league": league, "kit": kit,
                      "opponents": [(asdict(opponents[i][1]), opponents[i][2]) for i in foes]})
        saved = disk.get(key) if disk is not None else None
        if saved is None:
            cells = []
            for index in foes:
                _, other, other_kit = opponents[index]
                try:
                    own = self.matchups.fighter(stats, *kit, league)
                    foe = self.matchups.fighter(other, *other_kit, league)
                except SpecialMechanicRequired:
                    cells.append(None)
                    continue
                for shields in range(3):
                    for seed in (0, 1):
                        result = self.matchups.margin_result(own, foe, shields, seed)
                        if result.reason != "faint":
                            cells.append(None)
                            continue
                        win = {"a": 1, "b": -1}.get(result.winner, 0)
                        # Changes below three HP or eight energy can be noise.
                        cells.append((win, (result.hp_a - result.hp_b) // 4,
                                      (result.energy_a - result.energy_b) // 8,
                                      result.shields_a - result.shields_b))
            saved = {"cells": cells}
            if disk is not None:
                disk.put(key, saved)
        cells = saved["cells"]
        if len(cells) != len(foes) * 6 or None in cells:
            return {}, False
        return {(index, "duel", f"{cell % 6 // 2} shields seed {cell % 2}"):
                tuple(cells[cell]) for cell, index in enumerate(i for i in foes for _ in range(6))}, True

    def describe(self, scoped, profiles, better, worse):
        scope, metric = scoped
        target, league, maximum = scope
        index, kind, move = metric
        scenario, foe, _ = self.opponents(league)[index]
        name = self.catalog.species[foe.species_id]["speciesName"]
        stage = self.catalog.species[target]["speciesName"]
        lead = f"{league.split()[0]} {stage} vs {name} {scenario}"
        if kind == "CMP":
            outcomes = {-1: "loses", 0: "ties", 1: "wins"}
            return f"{lead} CMP {outcomes[better]} vs {outcomes[worse]} (opponent Atk {foe.attack:.2f})"
        if kind == "duel":
            return f"{lead} {move} outcome/margin {better} vs {worse}"
        before, after = profiles
        hits = f"{abs(better)} vs {abs(worse)} hits"
        return f"{lead} {kind} {move.replace('_', ' ')} {before} vs {after} damage, {hits}"

    @cache
    def field_reference(self, sid, league, maximum):
        """Select a compromise from exact legal attack, bulk and product extremes."""
        pool = tuple(dict.fromkeys(stats for _, stats in self.spreads(sid, league, maximum, attack_bands=8)
                                   if league == "Little League" or stats.cp >= .8 * CAPS[league]))
        if not pool:
            return None
        vectors = [self.static(stats, league)[0] for stats in pool]
        ideal = {key: max(vector[key] for vector in vectors) for key in vectors[0]}

        def selection(index):
            # Group the correlated IV scenarios of the same opponent into
            # fractions of their scenario count before aggregating.
            vector = vectors[index]
            loss, _ = self.weighted_misses(league, lagging(vector, ideal), ideal)
            return loss, -pool[index].stat_product, pool[index].ivs

        return pool[min(range(len(pool)), key=selection)]

    @cache
    def scenario_counts(self, league):
        counts = defaultdict(int)
        for _, foe, _ in self.opponents(league):
            counts[foe.species_id] += 1
        return counts

    def weighted_misses(self, league, missed, universe):
        opponents = self.opponents(league)
        counts = self.scenario_counts(league)

        def weight(key):
            index, kind, _ = key
            return (2 if kind in {"CMP", "duel"} else 1) / counts[opponents[index][1].species_id]

        return sum(map(weight, missed)), sum(map(weight, universe))

    def exposure(self, league, missing, points):
        """Count an opponent build once even when several of its moves differ."""
        opponents = self.opponents(league)
        counts = self.scenario_counts(league)

        def weighted(keys):
            ids = {key[0] for key in keys}
            return sum(1 / counts[opponents[index][1].species_id] for index in ids)

        return weighted(missing), weighted(points)

    def owned_example(self, group, results):
        for offset, (left, *_) in enumerate(group):
            for right, *_ in group[offset + 1:]:
                a, b = results[left.index], results[right.index]
                for scope in sorted(a.keys() & b.keys()):
                    _, one, first, *_ = a[scope]
                    _, two, second, *_ = b[scope]
                    examples = []
                    for kind in ("CMP", "attack", "bulk"):
                        key = next((metric for metric in one if metric[1] == kind
                                    and metric in two and one[metric] != two[metric]), None)
                        if key is None:
                            continue
                        if one[key] > two[key]:
                            leader, ahead, behind, raw_a, raw_b = left, one, two, first, second
                        else:
                            leader, ahead, behind, raw_a, raw_b = right, two, one, second, first
                        examples.append(f"{'/'.join(map(str, leader.ivs))} "
                                        + self.describe((scope, key), (raw_a.get(key), raw_b.get(key)),
                                                        ahead[key], behind[key]))
                    if examples:
                        return "Key owned differences: " + " / ".join(examples)
        return None

    def evaluate_group(self, group):
        """Evaluate practical references and each physical copy's coverage."""
        builds = defaultdict(dict)
        profiles = {}
        complete = defaultdict(lambda: True)
        for scan, _, levels, possible, issues in group:
            complete[scan.index] = not issues
            for build in possible:
                target, league = build["species_id"], build["league"]
                stats = build["stats"]
                if league not in CAPS or stats is None:
                    continue
                if league == "Little League":
                    if not little_eligible(self.catalog.species[target]):
                        continue
                elif stats.cp < .8 * CAPS[league]:
                    continue
                if list(levels) != build["scan_levels"]:
                    complete[scan.index] = False
                    continue
                scope = target, league, build["max_level"]
                builds[scope][scan.index] = stats
                profiles[scan.index, scope] = stats
        results = defaultdict(dict)
        for scope, copies in builds.items():
            target, league, maximum = scope
            reference = self.field_reference(target, league, maximum) if self.kits[target] else None
            if reference is None:
                for index in copies:
                    complete[index] = False
                continue
            reference_points, reference_raw, valid = self.static(reference, league)
            raw_profiles = {index: self.static(stats, league) for index, stats in copies.items()}
            # Sample a neutral panel case and the first changed damage case.
            # The static pass still checks every opponent, spread and move.
            opponents = self.opponents(league)
            first = next((i for i, (_, foe, _) in enumerate(opponents)
                          if not self.catalog.species[foe.species_id].get("formChange")), None)
            changed = next((key[0] for key, damage in reference_raw.items()
                            if any(raw.get(key) != damage for _, raw, _ in raw_profiles.values())), first)
            foes = tuple(dict.fromkeys(i for i in (first, changed) if i is not None))
            ref_duels, ref_valid = self.duel_points(reference, league, foes) if foes else ({}, False)
            ref_points = reference_points | ref_duels
            for index, stats in copies.items():
                points, raw, own_valid = raw_profiles[index]
                duels, duel_valid = self.duel_points(stats, league, foes) if foes else ({}, False)
                points = points | duels
                complete[index] &= valid and own_valid and ref_valid and duel_valid
                missing = lagging(points, ref_points)
                weighted, total = self.exposure(league, missing, ref_points)
                results[index][scope] = (reference, points, raw, missing, weighted, total, ref_points, reference_raw)
        return profiles, results, complete

    def report(self, scans):
        groups = defaultdict(list)
        for scan in scans:
            sid, levels, builds, issues = self.projections.project(scan, leagues=CAPS, include_stat_product=False)
            # Cross-sex replacements are disallowed whenever the reachable
            # sex-restricted stage differs.
            sex = scan_gender(scan) if sid in {"lechonk", "espurr", "basculin", "litleo",
                                               "burmy_plant", "burmy_trash", "burmy_sandy",
                                               "snorunt", "combee", "kirlia", "ralts", "salandit"} else None
            groups[(sid, scan.raw["Name"], scan.raw.get("Form", ""), scan.raw.get("Shadow/Purified", ""), sex)].append(
                (scan, sid, levels, builds, issues))
        sizes = ", ".join(f"{league.split()[0]} {len(self.scenario_counts(league))} forms/"
                          f"{len(self.opponents(league))} kits and spreads" for league in CAPS)
        out = ["Brackets: exported Great / Ultra / Little Rank %. Letters: old stat product > practical.",
               "Practical rank 1 is the lowest weighted threshold loss among exact legal representative spreads.",
               "Panel coverage: " + sizes,
               "A dash means usable evidence is unavailable. Duel results sample up to two opponent builds "
               "per stage, at zero through two shields with two seeds."]
        up = down = transfers = 0
        for (_, name, form, status, sex), group in sorted(groups.items(), key=lambda pair: str(pair[0][1:]).casefold()):
            profiles, results, complete = self.evaluate_group(group)
            label = name + (f" ({form})" if form and form.casefold() != "normal" else "")
            if status and status.casefold() not in {"0", "normal", "none"}:
                label += f" ({ {'1': 'Shadow', '2': 'Purified'}.get(status, status) })"
            if sex:
                label += f" ({sex})"
            out.append(label)
            owned = self.owned_example(group, results)
            if owned:
                out.append(owned)
            selected = []
            for scan, sid, levels, _, issues in sorted(group, key=lambda item: (
                    not item[0].absolute_keep, -min(item[2], default=0),
                    -sum(float(item[0].rank_percent(league) or 0) for league in CAPS), item[0].index)):
                index = scan.index
                grades, details = [], []
                scopes = results[index]
                for league, suffix in SUFFIXES.items():
                    old = stat_letter(scan.league_percent("Stat Product", suffix))
                    league_scopes = [(scope, point) for scope, point in scopes.items() if scope[1] == league]
                    # Deduplicate the regular and Best Buddy builds when their
                    # modeled points and reference are identical.
                    by_target = {}
                    for scope, point in league_scopes:
                        previous = by_target.get(scope[0])
                        if previous is None or (point[4] / (point[5] or 1) <
                                                previous[1][4] / (previous[1][5] or 1)):
                            by_target[scope[0]] = scope, point
                    weighted = sum(point[4] for _, point in by_target.values())
                    total = sum(point[5] for _, point in by_target.values())
                    new = rank_grade(weighted, total)
                    if old != "—" and new != "—":
                        up += new < old
                        down += new > old
                    grades.append(f"{league.split()[0]} {old}>{new}")
                    if not by_target:
                        continue
                    target_scope, point = max(by_target.values(), key=lambda pair: pair[1][4])
                    _, values, raw, missing, _, _, ref_values, ref_raw = point
                    examples = []
                    for kind in ("CMP", "attack", "bulk", "duel"):
                        key = next((metric for metric in missing if metric[1] == kind and metric in values), None)
                        if key is not None:
                            examples.append(self.describe((target_scope, key), (ref_raw.get(key), raw.get(key)),
                                                          ref_values[key], values[key]))
                    stages = ", ".join(
                        f"{scope[0]} {'/'.join(map(str, stage[0].ivs))} {rank_grade(stage[4], stage[5])}"
                        for scope, stage in sorted(by_target.values()))
                    details.append(f"{league.split()[0]} refs {stages} | {target_scope[0]} "
                                   f"{len(ref_values) - len(missing)}/{len(ref_values)} points"
                                   + (", " + " / ".join(examples[:2]) if examples else ""))
                replacement = None
                if complete[index] and scopes and not (scan.absolute_keep or is_favorite(scan)):
                    for peer, peer_levels in selected:
                        if not complete[peer.index] or min(peer_levels, default=0) < min(levels, default=0):
                            continue
                        if self.covers(index, peer.index, scopes, profiles, results):
                            replacement = peer
                            break
                action = f"keep {copy_label(scan)}"
                reason = "protected IVs" if scan.absolute_keep else "distinct coverage or no verified replacement"
                if replacement:
                    action = f"transfer {copy_label(scan)} unless you have a reason to keep it"
                    reason = f"covered by {copy_label(replacement)}"
                    transfers += 1
                else:
                    selected.append((scan, levels))
                    if not complete[index] and not scan.absolute_keep:
                        reason = "; ".join(issues) or "partial modeled coverage"
                ranks = "/".join(value.removesuffix("%") or "—" for value in exported_ranks(scan).values())
                out.append(f"{action} [{ranks}] {' '.join(grades)} | {reason}"
                           + (" | " + "; ".join(details) if details else ""))
        out.append(f"Copies: {len(scans)}. Keep: {len(scans) - transfers}. Transfer: {transfers}. "
                   f"League grades up: {up}. Down: {down}.")
        return "\n".join(out) + "\n"

    @staticmethod
    def covers(index, peer, scopes, profiles, results):
        for scope, (_, points, raw, *_) in scopes.items():
            if scope not in results[peer]:
                return False
            _, other, other_raw, *_ = results[peer][scope]
            if lagging(other, points):
                return False
            # A neutral one-damage advantage with equal hit counts is not a
            # reported point, but it can still block an irreversible call.
            if any((key[1] == "attack" and damage > other_raw[key]) or
                   (key[1] == "bulk" and damage < other_raw[key]) for key, damage in raw.items()):
                return False
            if profiles[peer, scope].level > profiles[index, scope].level:
                return False
        return True

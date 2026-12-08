"""Date-scoped opponent panels for the Poké Genie storage workflow."""
from dataclasses import asdict, dataclass, replace
from datetime import date
from functools import cache, lru_cache

from research_engine.battle_state_core import Move, SpecialMechanicRequired

from .cup_config import eligible_species, load_cup
from .experiment_cache import dependencies, digest
from .form_duel import form_duel, form_member
from .matchup_ivs import static_matchup
from .pokegenie_storage import LEAGUES, MASTER_CAP
from .rulesets import RULESETS, is_mega_form, require_format_forms, ruleset_preflight
from .shield_duel import duel, effectiveness, hit_damage, make_fighter
from .special_adapters import SUPPORTED_ENTRY_FORMS
from .source_cup_filters import source_cup_matching_ids
from .trait_index import SPECIAL_STATE_FORMS
from .catalog import battle_stats

LEAGUE_NAMES = {name.split()[0].lower(): name for name in (*LEAGUES, "Little League")}


def meaningful_win(result):
    return (result.reason == "faint" and result.winner == "a"
            and (result.hp_a > 3 or result.energy_a >= 8 or result.shields_a > 0))


def fixed_duel(own, foe, shields, seed):
    if own.form_member is not None or foe.form_member is not None:
        return form_duel(own, foe, shields, shields, chance_seed=seed, fixed=True)
    return duel(own, foe, shields, shields, plan_for=None, chance_seed=seed)


@lru_cache(maxsize=131072)
def damage_curve(power, stab, atk, defense, eff, attack_changes, defense_changes,
                 shadow_attack, shadow_defense):
    attack_stages = range(-4, 5) if attack_changes else (0,)
    defense_stages = range(-4, 5) if defense_changes else (0,)
    return tuple(hit_damage(power, stab, atk, defense, eff, a, d, shadow_attack, shadow_defense)
                 for a in attack_stages for d in defense_stages)


@dataclass(frozen=True)
class DuelScope:
    league: str
    opponents: tuple


@dataclass(frozen=True)
class Panel:
    name: str
    league: str
    source: str
    observed_from: date
    observed_through: date
    allowed: frozenset
    opponents: tuple
    max_level: int
    basis: str


class Matchups:
    def __init__(self, projections, panel_specs, as_of, disk_cache=None, *, excluded_leagues=()):
        self.projections = projections
        self.catalog = projections.catalog
        self.as_of = as_of
        self.disk_cache = disk_cache
        self.ordinary_cells = {}
        self.cache_dependencies = dependencies(self.catalog) if disk_cache is not None else None
        self.excluded_leagues = frozenset(excluded_leagues)
        self.panels = tuple(panel for spec in panel_specs
                            if (panel := self.read_panel(spec)).league not in self.excluded_leagues)
        if len({p.name for p in self.panels}) != len(self.panels):
            raise ValueError("Panel names must be unique")

    def read_panel(self, spec):
        name, source = spec["name"], spec["source"]
        first, last = (date.fromisoformat(spec[key]) for key in ("observed_from", "observed_through"))
        if not name.strip() or not source.strip() or not first <= last <= self.as_of:
            raise ValueError("Invalid panel name, provenance or evidence dates")
        if "cup_file" in spec:
            cup = load_cup(spec["cup_file"])
            allowed = frozenset(p["speciesId"] for p in eligible_species(self.catalog, cup)[0])
            league, cap, maximum = LEAGUE_NAMES[cup.league], cup.cp_cap, cup.max_level
            if cap != (LEAGUES.get(league, 500) or MASTER_CAP) or maximum not in (50, 51):
                raise ValueError("Storage panels require standard league cap and level 50 or 51")
        elif "source_cup" in spec:
            cap = spec["source_cp"]
            short = {500: "little", 1500: "great", 2500: "ultra", 10000: "master"}[cap]
            league, maximum = LEAGUE_NAMES[short], spec["source_maximum"]
            allowed = frozenset(sid for sid in source_cup_matching_ids(self.catalog, spec["source_cup"], cap)
                                if self.catalog.species[sid].get("released") is True
                                and (spec["allow_mega"] or not is_mega_form(self.catalog.species[sid])))
            if short == "master":
                cap = None
        else:
            rid = spec["ruleset_id"]
            if rid not in RULESETS:
                raise ValueError(f"Unknown ruleset {rid}")
            short, cap = RULESETS[rid]
            league = LEAGUE_NAMES[short]
            label = f"{short} research"
            if rid.startswith("mega_"):
                label += " mega"
            if "halloween" in rid:
                label += " halloween"
            rules = ruleset_preflight({"format_id": label, "ruleset_id": rid})
            allowed = frozenset(sid for sid in self.catalog.species if self.admitted(sid, rules))
            maximum = spec.get("max_level", 51)
        opponents = []
        for opponent in spec["opponents"]:
            sid, level = opponent["species_id"], opponent["level"]
            if sid not in allowed or not self.catalog.species[sid].get("levelFloor", 1) <= level <= maximum:
                raise ValueError(f"Opponent {sid} is outside panel {name}")
            stats = battle_stats(self.catalog.species[sid], tuple(opponent["ivs"]), level,
                                 self.projections.cpms)
            if cap is not None and stats.cp > cap:
                raise ValueError(f"Opponent {sid} is above the cap for {name}")
            fast, charges = opponent["fast_move"], tuple(opponent["charged_moves"])
            if (fast, charges) not in self.loadouts(sid):
                # Source combinations use source order. Either charge ordering is valid.
                if (fast, tuple(reversed(charges))) not in self.loadouts(sid):
                    raise ValueError(f"Opponent {sid} has a loadout outside the catalog")
            opponents.append((stats, fast, charges))
        if not opponents or len(set(opponents)) != len(opponents):
            raise ValueError("Each panel requires distinct explicit opponent builds")
        return Panel(name, league, source, first, last, allowed, tuple(opponents), maximum,
                     spec.get("basis", "explicit local evidence"))

    def admitted(self, sid, rules):
        if self.catalog.species[sid].get("released") is not True:
            return False
        try:
            require_format_forms(self.catalog, [sid], rules, context="Storage matchup")
        except ValueError:
            return False
        return True

    @cache
    def loadouts(self, sid):
        return tuple((m.fast_move, m.charged_moves) for m in
                     self.catalog.move_sets(sid, include_one_charge_variants=True))

    @lru_cache(maxsize=4096)
    def fighter(self, stats, fast_id, charges, league):
        sid = stats.species_id
        record = self.catalog.species[sid]
        fast, *charged = (Move.from_gm(self.catalog.moves[key]) for key in (fast_id, *charges))
        if (any(m.damage_method or m.is_mega_move for m in (fast, *charged))
                or record.get("extraChargedMoves") or "supermega" in record.get("tags", ())):
            raise SpecialMechanicRequired(sid)
        if sid not in SUPPORTED_ENTRY_FORMS and (
                record.get("formChange") or record.get("nativeStatBuffs")
                or sid in SPECIAL_STATE_FORMS - {"smeargle"}):
            raise SpecialMechanicRequired(sid)
        fighter = make_fighter(sid, record["types"], stats.attack, stats.defense, stats.hp,
                               "shadow" in record.get("tags", ()), fast, tuple(charged))
        if sid in SUPPORTED_ENTRY_FORMS:
            member = form_member(self.catalog, sid, stats, self.projections.cpms,
                                 LEAGUES.get(league, 500), fast, tuple(charged))
            fighter = replace(fighter, form_member=member)
        return fighter

    @staticmethod
    def damage_signature(attacker, defender):
        # Every native fixed-policy damage read is covered, including all
        # possible levels of any affected stage. Extra stages only cost reuse.
        attack_changes = (any(m.chance and m.self_attack for m in attacker.charges)
                          or any(m.chance and m.opp_attack for m in defender.charges))
        defense_changes = (any(m.chance and m.self_defense for m in defender.charges)
                           or any(m.chance and m.opp_defense for m in attacker.charges))
        moves = [(attacker.fast_power, attacker.fast_stab, attacker.fast_type)]
        moves.extend((m.power, m.stab, m.move_type) for m in attacker.charges)
        return tuple(damage_curve(power, stab, attacker.attack, defender.defense,
                                  effectiveness(kind, defender.types), attack_changes,
                                  defense_changes, attacker.shadow_attack, defender.shadow_defense)
                     for power, stab, kind in moves)

    @staticmethod
    def trajectories(own, foe, dynamic):
        stochastic = dynamic or any(0 < m.chance < 1 for m in (*own.charges, *foe.charges))
        seeds = (0, 1) if stochastic else (0,)
        outcomes = []
        for shields in range(3):
            for seed in seeds:
                result = fixed_duel(own, foe, shields, seed)
                outcome = result.winner if result.reason == "faint" else "unknown"
                outcomes.append((shields, seed, outcome))
                if not stochastic:
                    outcomes.append((shields, 1, outcome))
        return tuple(outcomes)

    @lru_cache(maxsize=65536)
    def opponent_cells(self, stats, fast, charges, opponent, league):
        other, foe_fast, foe_charges = opponent
        own = self.fighter(stats, fast, charges, league)
        foe = self.fighter(other, foe_fast, foe_charges, league)
        if own.form_member is not None or foe.form_member is not None:
            return self.trajectories(own, foe, True)
        cmp = (own.attack > foe.attack) - (own.attack < foe.attack)
        key = (stats.species_id, stats.hp, fast, charges, opponent, cmp,
               self.damage_signature(own, foe), self.damage_signature(foe, own))
        if key not in self.ordinary_cells:
            if len(self.ordinary_cells) >= 100_000:
                self.ordinary_cells.clear()
            self.ordinary_cells[key] = self.trajectories(own, foe, False)
        return self.ordinary_cells[key]

    @lru_cache(maxsize=8192)
    def results(self, stats, fast, charges, panel):
        wins, losses, draws, unknown = set(), set(), set(), set()
        for number, opponent in enumerate(panel.opponents):
            try:
                for shields, seed, outcome in self.opponent_cells(
                        stats, fast, charges, opponent, panel.league):
                    key = (number, shields, seed)
                    if outcome == "unknown":
                        unknown.add(key)
                    elif outcome == "a":
                        wins.add(key)
                    elif outcome == "b":
                        losses.add(key)
                    else:
                        draws.add(key)
            except SpecialMechanicRequired:
                unknown.add((number, "unsupported"))
        return frozenset(wins), frozenset(losses), frozenset(draws), frozenset(unknown)

    @lru_cache(maxsize=16384)
    def robust_wins(self, stats, fast, charges, scope, wins):
        if not wins:
            return ()
        own = self.fighter(stats, fast, charges, scope.league)
        strong = []
        for number, shields, seed in wins:
            foe = self.fighter(*scope.opponents[number], scope.league)
            stochastic = (own.form_member is not None or foe.form_member is not None
                          or any(0 < m.chance < 1 for m in (*own.charges, *foe.charges)))
            result = self.margin_result(own, foe, shields, seed if stochastic else 0)
            if result.winner != "a" or result.reason != "faint":
                raise ValueError("Saved storage matchup win differs from native replay")
            if meaningful_win(result):
                strong.append((number, shields, seed))
        return tuple(strong)

    @staticmethod
    @lru_cache(maxsize=8192)
    def margin_result(own, foe, shields, seed):
        return fixed_duel(own, foe, shields, seed)

    @cache
    def assess(self, stats, maximum, panel):
        scope = DuelScope(panel.league, panel.opponents)
        assessment = self.assess_with_margins(stats, maximum, scope)
        return dict(assessment, panel=panel.name) if assessment is not None else None

    @lru_cache(maxsize=16384)
    def assess_with_margins(self, stats, maximum, scope):
        assessment = self.assess_scope(stats, maximum, scope)
        if assessment is None or "fast_move" not in assessment or assessment["unresolved_cells"]:
            return assessment
        fast, charges = assessment["fast_move"], tuple(assessment["charged_moves"])
        reference = self.projections.reference(stats.species_id, scope.league, maximum)
        win_cells = tuple(map(tuple, assessment["wins"]))
        reference_cells = tuple(map(tuple, assessment["reference_wins"]))
        key = None
        if self.disk_cache is not None:
            key = digest({"kind": "pokegenie-storage-win-margins-v1",
                          "dependencies": self.cache_dependencies,
                          "stats": asdict(stats), "reference": asdict(reference),
                          "opponents": [(asdict(other), f, c) for other, f, c in scope.opponents],
                          "league": scope.league, "moves": (fast, charges),
                          "wins": win_cells, "reference_wins": reference_cells})
            cached = self.disk_cache.get(key)
            if cached is not None:
                return dict(assessment, **cached)
        margins = {
            "robust_wins": [list(cell) for cell in self.robust_wins(stats, fast, charges, scope, win_cells)],
            "robust_reference_wins": [list(cell) for cell in
                                      self.robust_wins(reference, fast, charges, scope, reference_cells)],
        }
        if key is not None:
            self.disk_cache.put(key, margins)
        return dict(assessment, **margins)

    @lru_cache(maxsize=16384)
    def assess_scope(self, stats, maximum, scope):
        if self.disk_cache is None:
            return self.evaluate(stats, maximum, scope)
        key = digest({
            "kind": "pokegenie-storage-matchup-v2", "dependencies": self.cache_dependencies,
            "stats": asdict(stats), "comparison_maximum": maximum, "league": scope.league,
            "opponents": [(asdict(other), fast, charges) for other, fast, charges in scope.opponents],
        })
        cached = self.disk_cache.get(key)
        if cached is not None:
            return cached["assessment"]
        result = self.evaluate(stats, maximum, scope)
        self.disk_cache.put(key, {"assessment": result})
        return result

    @lru_cache(maxsize=256)
    def reference_kits(self, reference, scope):
        return tuple((fast, charges, self.results(reference, fast, charges, scope))
                     for fast, charges in self.loadouts(reference.species_id))

    def evaluate(self, stats, maximum, scope):
        sid = stats.species_id
        reference = self.projections.reference(sid, scope.league, maximum)
        if reference is None:
            return None
        tested = []
        for fast, charges, (base_wins, _, base_draws, base_unknown) in self.reference_kits(reference, scope):
            wins, losses, draws, unknown = self.results(stats, fast, charges, scope)
            tested.append((fast, charges, base_wins, wins, losses, base_unknown | unknown,
                           base_draws, draws))
        if not tested:
            return {"status": "unresolved", "movesets_tested": 0,
                    "species_wins": 0, "possible_wins": [], "unresolved_cells": 1}
        # Use one fixed moveset over the panel. Keep alternate profiles that
        # preserve the reference wins for their own loadout and add coverage.
        attainable = max(len(t[2]) for t in tested)
        qualified = [t for t in tested if t[3] and t[2] <= t[3]
                     and not t[5] and not t[4] & t[6] and len(t[3]) >= attainable
                     and (scope.league != "Master League" or min(stats.ivs) >= 14)]
        pool = qualified or tested
        fast, charges, base_wins, wins, losses, _, base_draws, draws = max(
            pool, key=lambda t: (len(t[3]), -len(t[4].intersection(t[2])), -len(t[5]))
        )
        species = self.catalog.species[sid]
        points = []
        for other, foe_fast, _ in scope.opponents:
            opponent = self.catalog.species[other.species_id]
            try:
                actual = static_matchup(stats, species, other, opponent, catalog=self.catalog,
                                        focal_fast=fast, opponent_fast=foe_fast)
                baseline = static_matchup(reference, species, other, opponent, catalog=self.catalog,
                                          focal_fast=fast, opponent_fast=foe_fast)
            except ValueError:
                continue
            metrics = ("outgoing_fast_damage", "incoming_fast_damage", "fast_hits_to_faint_self",
                       "fast_hits_to_faint_opponent", "cmp")
            points.append({"opponent": other.species_id, "opponent_ivs": other.ivs,
                           "opponent_fast": foe_fast,
                           "changes": {key: [baseline[key], actual[key]] for key in metrics
                                       if baseline[key] != actual[key]}})
        possible_wins = frozenset().union(*(item[3] for item in tested))
        incomplete = max(len(item[5]) for item in tested)
        return {"status": ("qualified" if qualified else "unresolved" if incomplete else
                           "iv_regression" if attainable or possible_wins else "no_panel_win"),
                "species_wins": attainable, "possible_wins": sorted(possible_wins),
                "possible_draws": sorted(frozenset().union(*(item[7] for item in tested))),
                "draws": sorted(draws),
                "movesets_tested": len(tested), "fast_move": fast, "charged_moves": charges,
                "wins": sorted(wins), "reference_wins": sorted(base_wins),
                "iv_win_losses": sorted(losses & base_wins),
                "iv_draw_losses": sorted(losses & base_draws),
                "missed_reference_wins": sorted(base_wins - wins),
                "unresolved_cells": incomplete, "breakpoints": points}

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
from .shield_duel import duel, make_fighter
from .special_adapters import SUPPORTED_ENTRY_FORMS
from .source_cup_filters import source_cup_matching_ids
from .trait_index import SPECIAL_STATE_FORMS
from .catalog import battle_stats

LEAGUE_NAMES = {name.split()[0].lower(): name for name in (*LEAGUES, "Little League")}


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
    def __init__(self, projections, panel_specs, as_of, disk_cache=None):
        self.projections = projections
        self.catalog = projections.catalog
        self.as_of = as_of
        self.disk_cache = disk_cache
        self.cache_dependencies = dependencies(self.catalog) if disk_cache is not None else None
        self.panels = tuple(self.read_panel(spec) for spec in panel_specs)
        if len({p.name for p in self.panels}) != len(self.panels):
            raise ValueError("Panel names must be unique")

    def read_panel(self, spec):
        name, source = spec["name"], spec["source"]
        first, last = (date.fromisoformat(spec[key]) for key in ("observed_from", "observed_through"))
        if not name.strip() or not source.strip() or not first <= last <= self.as_of:
            raise ValueError("Invalid panel name, provenance or evidence dates")
        if "cup_file" in spec:
            cup = load_cup(spec["cup_file"])
            allowed = frozenset(eligible_species(self.catalog, cup)[0])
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

    @lru_cache(maxsize=32768)
    def results(self, stats, fast, charges, panel):
        wins, losses, unknown = set(), set(), set()
        try:
            own = self.fighter(stats, fast, charges, panel.league)
        except SpecialMechanicRequired:
            return frozenset(), frozenset(), frozenset({("unsupported",)})
        for number, (other, foe_fast, foe_charges) in enumerate(panel.opponents):
            try:
                foe = self.fighter(other, foe_fast, foe_charges, panel.league)
                dynamic = own.form_member is not None or foe.form_member is not None
                stochastic = dynamic or any(0 < m.chance < 1 for m in (*own.charges, *foe.charges))
                trajectories = ((0,), (1,)) if stochastic else ((0, 1),)
                for shields in range(3):
                    for seeds in trajectories:
                        seed = seeds[0]
                        result = (form_duel(own, foe, shields, shields, chance_seed=seed) if dynamic
                                  else duel(own, foe, shields, shields, plan_for=None, chance_seed=seed))
                        keys = {(number, shields, item) for item in seeds}
                        if result.reason != "faint":
                            unknown.update(keys)
                        elif result.winner == "a":
                            wins.update(keys)
                        elif result.winner == "b":
                            losses.update(keys)
            except SpecialMechanicRequired:
                unknown.add((number, "unsupported"))
        return frozenset(wins), frozenset(losses), frozenset(unknown)

    @cache
    def assess(self, stats, maximum, panel):
        if self.disk_cache is None:
            return self.evaluate(stats, maximum, panel)
        key = digest({
            "kind": "pokegenie-storage-matchup-v1", "dependencies": self.cache_dependencies,
            "stats": asdict(stats), "comparison_maximum": maximum,
            "panel": panel.name, "league": panel.league,
            "opponents": [(asdict(other), fast, charges) for other, fast, charges in panel.opponents],
        })
        cached = self.disk_cache.get(key)
        if cached is not None:
            return cached["assessment"]
        result = self.evaluate(stats, maximum, panel)
        self.disk_cache.put(key, {"assessment": result})
        return result

    def evaluate(self, stats, maximum, panel):
        sid = stats.species_id
        reference = self.projections.reference(sid, panel.league, maximum)
        if reference is None:
            return None
        tested = []
        for fast, charges in self.loadouts(sid):
            base_wins, _, base_unknown = self.results(reference, fast, charges, panel)
            wins, losses, unknown = self.results(stats, fast, charges, panel)
            tested.append((fast, charges, base_wins, wins, losses, base_unknown | unknown))
        if not tested:
            return {"panel": panel.name, "status": "unresolved", "movesets_tested": 0}
        # Use one fixed moveset over the panel. Keep alternate profiles that
        # preserve the reference wins for their own loadout and add coverage.
        attainable = max(len(t[2]) for t in tested)
        qualified = [t for t in tested if t[3] and t[2] <= t[3]
                     and not t[5] and len(t[3]) >= attainable
                     and (panel.league != "Master League" or min(stats.ivs) >= 14)]
        pool = qualified or tested
        fast, charges, base_wins, wins, losses, unknown = max(
            pool, key=lambda t: (len(t[3]), -len(t[4].intersection(t[2])), -len(t[5]))
        )
        species = self.catalog.species[sid]
        points = []
        for other, foe_fast, _ in panel.opponents:
            opponent = self.catalog.species[other.species_id]
            try:
                actual = static_matchup(stats, species, other, opponent, catalog=self.catalog,
                                        focal_fast=fast, opponent_fast=foe_fast)
                baseline = static_matchup(reference, species, other, opponent, catalog=self.catalog,
                                          focal_fast=fast, opponent_fast=foe_fast)
            except ValueError:
                continue
            metrics = ("outgoing_fast_damage", "incoming_fast_damage", "fast_hits_to_faint_self", "cmp")
            points.append({"opponent": other.species_id, "opponent_ivs": other.ivs,
                           "opponent_fast": foe_fast,
                           "changes": {key: [baseline[key], actual[key]] for key in metrics
                                       if baseline[key] != actual[key]}})
        return {"panel": panel.name, "status": "qualified" if qualified else "unresolved",
                "movesets_tested": len(tested), "fast_move": fast, "charged_moves": charges,
                "wins": sorted(wins), "reference_wins": sorted(base_wins),
                "iv_win_losses": sorted(losses & base_wins),
                "missed_reference_wins": sorted(base_wins - wins),
                "unresolved_cells": len(unknown), "breakpoints": points}

"""Counterplay policy survives native 3v3 frozen request, cache and holdout."""
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.experiment_cache import ExperimentCache
from countercurrent.experiments import POLICIES, experiment_request, modeled_member, parse_build
from countercurrent.public_knowledge import public_combat_options
from countercurrent.rulesets import ruleset_preflight
from countercurrent.validation import evaluate_frozen
from research_engine import ordinary_team_battle
from research_engine.battle_state_core import ordinary_damage
from research_engine.public_battle_history import PublicHistory
from research_engine.public_counterplay import PublicCounterplayContext


TEAM = [
    {"species_id": "quagsire", "fast_move": "MUD_SHOT",
     "charged_moves": ["MUD_BOMB", "STONE_EDGE"]},
    {"species_id": "melmetal", "fast_move": "THUNDER_SHOCK",
     "charged_moves": ["ROCK_SLIDE", "SUPER_POWER"]},
    {"species_id": "altaria", "fast_move": "DRAGON_BREATH",
     "charged_moves": ["SKY_ATTACK", "DRAGON_PULSE"]},
]
OPPONENT = [
    {"species_id": "melmetal", "fast_move": "THUNDER_SHOCK",
     "charged_moves": ["DOUBLE_IRON_BASH", "DYNAMIC_PUNCH"]},
    {"species_id": "clodsire", "fast_move": "POISON_STING",
     "charged_moves": ["EARTHQUAKE", "STONE_EDGE"]},
    {"species_id": "tinkaton", "fast_move": "FAIRY_WIND",
     "charged_moves": ["GIGATON_HAMMER", "BULLDOZE"]},
]


def request():
    return {
        "mode": "review",
        "format_id": "Great public counterplay hypothesis",
        "ruleset_id": "ordinary_great_1500_v1",
        "team": TEAM,
        "max_candidates": 1,
        "scenarios": [{"id": "public-adversarial-hypothesis",
                       "basis": "hypothesis", "team": OPPONENT}],
        "own_policies": ["public_counterplay", "team_reserve_pressure",
                         "public_threat_bank", "preserve_expensive"],
        "opponent_policies": ["public_counterplay", "protect_cheap"],
        "seeds": [0],
        "max_turns": 900,
    }


class CounterplayExperimentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def member(self, rules, cpms, species, fast, *charged, **extra):
        build = parse_build(self.catalog, dict(species_id=species, fast_move=fast,
                                               charged_moves=list(charged), **extra))
        return modeled_member(self.catalog, build, cpms, ruleset=rules)

    def test_kingambit_rescores_its_ready_charge_when_rollout_vetoes_switch(self):
        cpms = load_reference_cpm()
        rules = ruleset_preflight(dict(format_id="Master", ruleset_id="ordinary_master_uncapped_v1"),
                                  catalog=self.catalog)
        kingambit = self.member(rules, cpms, "kingambit", "LOW_KICK", "KOWTOW_CLEAVE", "IRON_HEAD")
        palkia = self.member(rules, cpms, "palkia_origin", "DRAGON_BREATH", "AQUA_TAIL", "SPACIAL_REND")
        lugia = self.member(rules, cpms, "lugia", "DRAGON_TAIL", "AEROBLAST", "SKY_ATTACK")
        machamp = self.member(rules, cpms, "machamp", "COUNTER", "CROSS_CHOP", "ROCK_SLIDE")

        def state(member, **resources):
            return replace(member, combatant=replace(member.combatant, **resources))

        own = ordinary_team_battle.SideState((
            state(kingambit, hp=100, energy=40), state(palkia, hp=25), state(lugia, hp=25)), shields=0)
        foe = ordinary_team_battle.SideState((
            state(machamp, hp=70), state(palkia, hp=0), state(lugia, hp=0)), shields=0)
        knowledge = {"machamp": public_combat_options(self.catalog, "machamp", cpms, rules)}
        def battle(policy):
            return ordinary_team_battle.run_battle(
                own, foe, POLICIES[policy], POLICIES["protect_cheap"],
                public_combat=knowledge, max_turns=1)

        def initial_plan(record):
            event = next(e for e in record.events if e.startswith("a:counterplay:turn=0:"))
            return json.loads(event.removeprefix("a:counterplay:turn=0:"))

        # With no previously observed opponent kit, the rollout abstains.
        legacy = battle("public_rollout_switch")
        self.assertEqual(initial_plan(legacy)["action"], "switch")
        self.assertFalse(any(e.startswith(("a:swap:", "a:charge:")) for e in legacy.events))

        reconciled = battle("public_rollout_switch_reconciled")
        self.assertEqual(initial_plan(reconciled)["action"], "charge")
        self.assertTrue(any(e.startswith("a:charge:KOWTOW_CLEAVE:") for e in reconciled.events))
        with patch.object(ordinary_team_battle, "public_rollout_switch", return_value=1):
            accepted = battle("public_rollout_switch_reconciled")
        self.assertIn("a:swap:1", accepted.events)
        self.assertFalse(any(e.startswith("a:charge:") for e in accepted.events))

    def test_sableye_super_max_night_shade_uses_projected_bonus(self):
        cpms = load_reference_cpm()
        rules = ruleset_preflight(dict(format_id="Great Mega", ruleset_id="mega_great_1500_v1"),
                                  catalog=self.catalog)
        sableye = self.member(rules, cpms, "sableye_mega", "SHADOW_CLAW", "FOUL_PLAY",
                              "DAZZLING_GLEAM", mega_level=4)
        azumarill = self.member(rules, cpms, "azumarill", "BUBBLE", "ICE_BEAM", "PLAY_ROUGH")
        move = sableye.charged[-1]
        self.assertEqual(move.move_id, "NIGHT_SHADE_PLUS")

        def side(member):
            fainted = replace(member, combatant=replace(member.combatant, hp=0))
            return ordinary_team_battle.SideState((member, fainted, fainted), shields=0)

        def context(player, opponent):
            combatant = opponent.combatant
            history = PublicHistory(initial_stages_known_zero=True)
            history.observe_active(combatant.species_id, combatant.types, (100, 100), 1, 0)
            options = public_combat_options(self.catalog, combatant.species_id, cpms, rules)
            view = ordinary_team_battle._policy_view(
                side(player), side(opponent), public_opponent=history.snapshot(0),
                public_combat={combatant.species_id: options})
            return PublicCounterplayContext.from_view(view)

        attacking = context(sableye, azumarill)
        defending = context(azumarill, sableye)
        for planner, attacker, defender, forecast in (
                (attacking, sableye.combatant, attacking.target, attacking.outgoing_damage),
                (defending, defending.enemy, azumarill.combatant, defending.incoming_damage)):
            damage = forecast(planner.initial(), move)
            self.assertEqual(damage, ordinary_damage(
                attacker, defender, move, mega_move_multiplier=sableye.mega_move_multiplier))
            self.assertGreater(damage, ordinary_damage(attacker, defender, move, mega_move_multiplier=1.0))

    def test_full_battery_caches_and_is_explicitly_not_calibrated(self):
        raw = request()
        with tempfile.TemporaryDirectory() as work:
            with ExperimentCache(Path(work) / "counterplay.sqlite") as cache:
                first = experiment_request(self.catalog, raw, cache=cache)
                self.assertEqual(first["battery_cells"], 8)
                row = first["results"][0]
                self.assertEqual(row["total_cells"], 8)
                self.assertIn("public_counterplay", row["policy_results"])
                self.assertFalse(first["eligible_for_strategic_ranking"])
                self.assertFalse(first["human_behavior_model_used"])
                with patch("countercurrent.experiments.battle_cell",
                           side_effect=AssertionError("cached cells recomputed")):
                    replay = experiment_request(self.catalog, raw, cache=cache)
                self.assertEqual(first["results"], replay["results"])
                self.assertGreater(cache.hits, 0)

    def test_forced_counterplay_policy_runs_through_the_experiment(self):
        raw = request()
        raw["own_policies"] = ["public_counterplay_forced"]
        raw["opponent_policies"] = ["protect_cheap"]
        report = experiment_request(self.catalog, raw)
        row = report["results"][0]
        self.assertEqual(row["total_cells"], row["resolved_cells"])
        self.assertIn("public_counterplay_forced", row["policy_results"])
        self.assertFalse(report["eligible_for_strategic_ranking"])

    def test_frozen_counterplay_does_not_select_a_new_policy_on_holdout(self):
        raw = request()
        raw["own_policies"] = ["public_counterplay"]
        raw["opponent_policies"] = ["protect_cheap"]
        discovery = experiment_request(self.catalog, raw)
        holdout = deepcopy(raw["scenarios"])
        holdout[0]["id"] = "heldout_reverse_order_hypothesis"
        holdout[0]["team"] = list(reversed(holdout[0]["team"]))
        eval_result = evaluate_frozen(
            self.catalog, discovery,
            {"format_id": raw["format_id"],
             "scenarios": holdout,
             "opponent_policies": ["protect_cheap"],
             "seeds": [0]},
        )
        self.assertFalse(eval_result["policy_reselected_on_holdout"])
        self.assertEqual(
            eval_result["results_in_frozen_discovery_order_not_test_ranked"][0]["best_tested_policy"],
            "public_counterplay",
        )


if __name__ == "__main__":
    unittest.main()

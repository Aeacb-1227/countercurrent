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
from countercurrent.experiments import (POLICIES, experiment_request, modeled_member, parse_build,
                                        public_rollout_builder)
from countercurrent.public_knowledge import public_combat_options
from countercurrent.rulesets import ruleset_preflight
from countercurrent.validation import evaluate_frozen
from research_engine import ordinary_team_battle
from research_engine.battle_state_core import ordinary_damage
from research_engine.execution_inputs import ExecutionProfile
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

    def member(self, rules, cpms, species, fast, *charged, catalog=None, **extra):
        catalog = self.catalog if catalog is None else catalog
        build = parse_build(catalog, dict(species_id=species, fast_move=fast,
                                          charged_moves=list(charged), **extra))
        return modeled_member(catalog, build, cpms, ruleset=rules)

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

        def battle(policy, **kwargs):
            return ordinary_team_battle.run_battle(
                own, foe, POLICIES[policy], POLICIES["protect_cheap"],
                public_combat=knowledge, max_turns=1, **kwargs)

        def initial_plan(record):
            event = next(e for e in record.events if e.startswith("a:counterplay:turn=0:"))
            return json.loads(event.removeprefix("a:counterplay:turn=0:"))

        # No observed opponent moves. The rollout must abstain, although the
        # two-window planner prefers a switch to a charge, and a charge to fast.
        for policy in ("public_rollout_switch", "public_rollout_switch_reconciled"):
            with self.subTest(policy=policy):
                with patch.object(ordinary_team_battle, "public_rollout_switch",
                                  wraps=ordinary_team_battle.public_rollout_switch) as rollout:
                    vetoed = battle(policy)
                original = ordinary_team_battle.analyze_public_counterplay(rollout.call_args_list[0].args[1])
                self.assertEqual(original.action, "switch")
                self.assertEqual(initial_plan(vetoed)["move_id"], "KOWTOW_CLEAVE")
                self.assertTrue(any(e.startswith("a:charge:KOWTOW_CLEAVE:") for e in vetoed.events))
                with patch.object(ordinary_team_battle, "public_rollout_switch", return_value=1) as switch:
                    accepted = battle(policy)
                    switch.assert_called_once()
                    self.assertIn("a:swap:1", accepted.events)
                    self.assertFalse(any(e.startswith("a:charge:") for e in accepted.events))

        # An execution miss happens after committing an action. It must not
        # create a second switch attempt or a free charged attack.
        with patch.object(ordinary_team_battle, "public_rollout_switch", return_value=None) as switch:
            missed = battle("public_rollout_switch", execution_a=ExecutionProfile(miss_charge_probability=1))
            switch.assert_called_once()
            self.assertIn("a:execution:miss_charge:turn=0", missed.events)
            self.assertFalse(any(e.startswith(("a:swap:", "a:charge:")) for e in missed.events))
        with patch.object(ordinary_team_battle, "public_rollout_switch", return_value=1) as switch:
            missed = battle("public_rollout_switch", execution_a=ExecutionProfile(miss_switch_probability=1))
            switch.assert_called_once()
            self.assertIn("a:execution:miss_switch:turn=0", missed.events)
            self.assertFalse(any(e.startswith(("a:swap:", "a:charge:")) for e in missed.events))

    def test_kingambit_draws_solgaleos_shield_for_groudon_on_either_side(self):
        catalog = Catalog.pinned(season="daydream-destinations")
        cpms = load_reference_cpm()
        rules = ruleset_preflight(dict(format_id="Mega Master", ruleset_id="mega_master_uncapped_v1"),
                                  catalog=catalog)

        def member(species, fast, *charged):
            return self.member(rules, cpms, species, fast, *charged,
                               catalog=catalog, level=50, ivs=[15, 15, 15])

        def wounded(member, hp):
            return replace(member, combatant=replace(member.combatant, hp=hp))

        king = member("kingambit", "LOW_KICK", "FOUL_PLAY", "IRON_HEAD")
        groudon = member("groudon", "MUD_SHOT", "FIRE_PUNCH", "PRECIPICE_BLADES")
        sol = member("solgaleo", "FIRE_SPIN", "PSYCHIC_FANGS", "FLAMETHROWER")
        own = ordinary_team_battle.SideState((
            wounded(king, 50), wounded(groudon, 125), wounded(sol, 0)), shields=0)
        foe = ordinary_team_battle.SideState((sol, wounded(king, 0), wounded(groudon, 0)), shields=1)
        options = {"solgaleo": public_combat_options(catalog, "solgaleo", cpms, rules)}
        project = public_rollout_builder(catalog, cpms, rules)
        rollout = POLICIES["public_rollout_switch"]
        opponent = POLICIES["protect_cheap"]

        def play(label, policy, **kwargs):
            sides = (own, foe, policy, opponent) if label == "a" else (foe, own, opponent, policy)
            return ordinary_team_battle.run_battle(
                *sides, fresh_battle=True, public_rollout_member=project,
                public_combat=options, chance_seed=0, **kwargs)

        for label in ("a", "b"):
            with self.subTest(side=label):
                record = play(label, rollout)
                prefix = f"{label}:counterplay:turn=10:"
                plan, = [json.loads(e.removeprefix(prefix)) for e in record.events if e.startswith(prefix)]
                self.assertEqual((plan["action"], plan["move_id"]), ("charge", "FOUL_PLAY"))
                self.assertIn(f"{label}:charge:FOUL_PLAY:damage=1:shield=1:effect=0:turn=11", record.events)
                self.assertIn(f"{label}:forced_swap:1:turn=12", record.events)
                self.assertTrue(any(e.startswith(f"{label}:charge:PRECIPICE_BLADES:") and ":shield=0:" in e
                                    for e in record.events))
                self.assertEqual((record.winner, record.turns), (label, 28))

        # A policy committed to staying can never spend a decision on switching.
        staying = play("a", ordinary_team_battle._rollout_policy(rollout))
        self.assertFalse(any('"action":"switch"' in e for e in staying.events))
        self.assertEqual((staying.winner, staying.turns), ("a", 28))

        # The fallback can only use buttons allowed in the current shield phase.
        restricted = (("IRON_HEAD",), ("FIRE_PUNCH",), ("PSYCHIC_FANGS",))
        phases = tuple((row, tuple(move.move_id for move in mon.charged))
                       for row, mon in zip(restricted, own.members))
        for constraint in (dict(charge_allowlists_a=restricted), dict(charge_phases_a=phases)):
            with self.subTest(commitment=list(constraint)):
                masked = play("a", rollout, **constraint)
                self.assertFalse(any(e.startswith("a:charge:FOUL_PLAY:") for e in masked.events))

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

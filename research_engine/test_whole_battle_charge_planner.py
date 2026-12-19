import os
import unittest
from dataclasses import replace
from random import Random
from unittest.mock import patch

if __package__:
    from .battle_state_core import Combatant, Move
    from . import ordinary_team_battle as engine
    from .scenario_policy_battery import Policy
else:
    from battle_state_core import Combatant, Move
    import ordinary_team_battle as engine
    from scenario_policy_battery import Policy


OLD_GREEDY = Policy("protect", "cheap", "throw_ready", "stay", False, "a")
Member, SideState, run_battle = engine.Member, engine.SideState, engine.run_battle


class ForecastCursorTests(unittest.TestCase):
    def test_forecast_cursor_can_start_ahead_of_its_materialized_draws(self):
        source = Random(7)
        expected_source = Random(7)
        expected = [expected_source.random() for _ in range(7)]
        tape = [source.random()]
        branch = engine._ChanceCursor(source, tape, 5)
        self.assertEqual(branch.random(), expected[5])
        replay = engine._ChanceCursor(source, tape, 1)
        self.assertEqual(replay.random(), expected[1])
        self.assertEqual(branch.random(), expected[6])


def soonest_ko(outcome):
    """Test-only player. Rank the first opposing KO before the end result."""
    turn = outcome.matchup_ko_turn
    return (turn is not None, -(turn or 0))


def earliest_battle(a, b, opponent, **kwargs):
    module = run_battle.__module__.rpartition(".")[0]
    prefix = module + "." if module else ""
    with patch(prefix + "charge_planner._objective", soonest_ko):
        return run_battle(a, b, policy_b=opponent, **kwargs)


def assert_team_policy_baselines(test, a, b, planned, **kwargs):
    # Compare with both baselines while holding each scenario's CMP and
    # switch settings fixed.
    greedy_policy = replace(engine.DEFAULT_PLAYER, charge=OLD_GREEDY.charge)
    for opponent in (engine.DEFAULT_OPPONENT, engine.PVPOKE_STYLE_OPPONENT):
        candidate = planned if opponent == engine.DEFAULT_OPPONENT else run_battle(
            a, b, policy_b=opponent, **kwargs)
        greedy = run_battle(a, b, greedy_policy, opponent, **kwargs)
        earliest = earliest_battle(a, b, opponent, **kwargs)
        test.assertEqual(candidate.opponent_charge_policy, opponent.charge)
        score = candidate.objective(opponent_starting_shields=b.shields).levels()
        for name, baseline in (("greedy", greedy), ("soonest_ko", earliest)):
            with test.subTest(opponent=opponent.charge, baseline=name):
                test.assertGreaterEqual(score, baseline.objective(
                    opponent_starting_shields=b.shields).levels())


def fast(power, gain=1, turns=1):
    return Move("FAST", "water", power, energy_gain=gain, turns=turns)


def charge(name, power, cost, *, stages=(0, 0)):
    return Move(name, "water", power, energy_cost=cost, buffs=stages,
                buff_target="self" if stages != (0, 0) else None,
                buff_apply_chance=int(stages != (0, 0)))


def member(name, hp, attack, move, *charges, energy=0):
    combatant = Combatant(name, ("normal",), attack, 100, hp, hp, energy=energy)
    return Member(combatant, move, charges or (charge("SLOW", 1, 100),))


def tiny(name):
    return member(name, 1, 100, fast(1))


def side(first, second, third, *, shields=0):
    return SideState((first, second, third), shields=shields)


def charge_events(record, who="a"):
    return [event for event in record.events if event.startswith(who + ":charge:")]


class PlannerExecutionTests(unittest.TestCase):
    def test_wrong_button_cannot_be_anticipated_by_either_player(self):
        # Both buttons become ready together. We win priority, but only
        # KO knocks out the opposing lead before its lethal reply.
        own = side(member("own", 12, 110, fast(1, 35), charge("WEAK", 1, 35), charge("KO", 100, 35)),
                   tiny("a1"), tiny("a2"))
        foe = side(member("foe", 50, 100, fast(4, 35), charge("KILL", 100, 35)), tiny("b1"), tiny("b2"))
        profile = engine.ExecutionProfile(wrong_charge_probability=.5)

        def battle(player, seed):
            if player == "a":
                return run_battle(own, foe, execution_a=profile, execution_seed_a=seed)
            return run_battle(foe, own, engine.DEFAULT_OPPONENT, engine.DEFAULT_PLAYER,
                              execution_b=profile, execution_seed_b=seed)

        for player, opponent in (("a", "b"), ("b", "a")):
            with self.subTest(player=player):
                clean = battle(player, 0)
                wrong = battle(player, 1)
                self.assertEqual((clean.winner, wrong.winner), (player, opponent))
                self.assertIn(":charge:KO:", charge_events(clean, player)[0])
                self.assertIn(f"{player}:execution:wrong_charge:turn=1:intended=KO:actual=WEAK", wrong.events)
                self.assertIn(":charge:WEAK:", charge_events(wrong, player)[0])

    def test_opponents_future_shield_miss_cannot_change_the_opening_bait(self):
        a = side(member("a", 15, 110, fast(1, 5), charge("BAIT", 1, 25), charge("KO", 100, 55), energy=80),
                 tiny("a1"), tiny("a2"))
        b = side(member("b", 50, 100, fast(8, 5)), tiny("b1"), tiny("b2"), shields=1)
        profile = engine.ExecutionProfile(miss_shield_probability=.5)
        shielded = run_battle(a, b, execution_b=profile, execution_seed_b=0)
        missed = run_battle(a, b, execution_b=profile, execution_seed_b=1)
        self.assertIn(":charge:BAIT:damage=1:shield=1:", charge_events(shielded)[0])
        self.assertIn(":charge:BAIT:damage=1:shield=0:", charge_events(missed)[0])
        self.assertIn("b:execution:miss_shield:turn=0", missed.events)
        # Only after the miss can the planner see that the shield remains.
        self.assertIn(":charge:KO:", charge_events(shielded)[1])
        self.assertIn(":charge:BAIT:", charge_events(missed)[1])

    def test_live_delay_and_missed_attempt_survive_replanning(self):
        a = side(member("a", 28, 110, fast(1, 5, 2), charge("KO", 100, 35), energy=35),
                 tiny("a1"), tiny("a2"))
        b = side(member("b", 50, 100, fast(8, 5)), tiny("b1"), tiny("b2"))
        profile = engine.ExecutionProfile(charge_delay_turns=1, miss_charge_probability=.5)
        result = run_battle(a, b, execution_a=profile, execution_seed_a=1)
        # Two-turn fast attacks put the first attempt at turn 2 and its retry at turn 4.
        self.assertEqual([e for e in result.events if ":execution:" in e],
                         ["a:execution:charge_delay:turn=0:until=1", "a:execution:miss_charge:turn=2"])
        self.assertTrue(charge_events(result)[0].endswith(":turn=5"))


class WholeBattleChargePlannerTests(unittest.TestCase):
    def battle(self, a, b, *, phase_observer=None):
        baseline = os.environ.get("COUNTERCURRENT_CHARGE_TEST_BASELINE")
        if baseline == "greedy":
            return run_battle(a, b, OLD_GREEDY, OLD_GREEDY, phase_observer=phase_observer)
        if baseline == "soonest-ko":
            return earliest_battle(a, b, OLD_GREEDY, phase_observer=phase_observer)
        result = run_battle(a, b, policy_b=OLD_GREEDY, phase_observer=phase_observer)
        assert_team_policy_baselines(self, a, b, result)
        return result

    def test_unseen_live_buff_roll_does_not_change_the_opening_decision(self):
        safe = Move("SAFE", "normal", 45, energy_cost=40)
        risky = Move("RISKY", "normal", 25, energy_cost=40, buff_apply_chance=.5, buff_target="self", buffs=(4, 4))
        foe_charge = Move("FOE", "normal", 40, energy_cost=40)
        dead = tiny("dead")
        dead = replace(dead, combatant=replace(dead.combatant, hp=0))

        def battler(name, hp, energy, power, moves):
            return Member(Combatant(name, ("normal",), 100, 100, 100, hp, energy),
                          Move("TAP", "normal", power, energy_gain=5, turns=1), moves)

        a = side(battler("own", 14, 40, 10, (safe, risky)), dead, dead)
        b = side(battler("foe", 47, 0, 15, (foe_charge,)), dead, dead)

        def opening(seed):
            trace = run_battle(a, b, chance_seed=seed, max_turns=45)
            return next((event.split(":")[2] for event in charge_events(trace) if event.endswith("turn=1")), "fast")

        self.assertEqual(opening(0), opening(1))
        known_throw = a.replace_member(replace(a.current, charged=(risky,)))
        used = [charge_events(run_battle(known_throw, b, OLD_GREEDY, OLD_GREEDY, chance_seed=seed))[0]
                for seed in (0, 1)]
        self.assertIn("effect=0", used[0])
        self.assertIn("effect=1", used[1])

    def test_farm_the_lead_and_take_energy_into_next_matchup(self):
        a = side(member("a1", 100, 120, fast(10, 5), charge("NUKE", 100, 50), energy=50),
                 tiny("a2"), tiny("a3"))
        b = side(member("b1", 20, 100, fast(1)), member("b2", 55, 100, fast(180)),
                 tiny("b3"))
        # Three 8-damage Fast Attacks KO 20 HP and raise energy to 65. Against
        # the next opponent 78 damage KOs 55 before its 118-damage Fast Attack.
        # The two greedy policies spend the initial 50 energy on the 20 HP lead.
        result = self.battle(a, b)
        self.assertEqual((result.winner, result.turns), ("a", 6))
        self.assertEqual(charge_events(result), ["a:charge:NUKE:damage=78:shield=0:effect=0:turn=4"])

    def test_bait_a_shield_then_bank_the_nuke_for_the_next_opponent(self):
        a = side(member("a1", 100, 120, fast(5, 5),
                        charge("BAIT", 1, 25), charge("BOOST", 100, 60, stages=(3, 0)), energy=80),
                 tiny("a2"), tiny("a3"))
        b = side(member("b1", 7, 100, fast(1)), member("b2", 60, 100, fast(180)),
                 tiny("b3"), shields=1)
        # A shielded bait reduces 7 HP to 6 and leaves 80 - 25 = 55 energy.
        # Two 4-damage fasts finish the lead and bank 65 energy for 78 damage
        # into the next 60 HP foe. Farming straight away KOs on turn two but
        # leaves a shield for that foe. Repeating BAIT spends 25 more energy.
        result = self.battle(a, b)
        self.assertEqual((result.winner, result.turns), ("a", 7))
        self.assertEqual(charge_events(result), [
            "a:charge:BAIT:damage=1:shield=1:effect=0:turn=1",
            "a:charge:BOOST:damage=78:shield=0:effect=1:turn=5",
        ])

    def test_chip_leaves_a_teammate_the_ko_and_its_energy(self):
        a = side(member("a1", 20, 110, fast(1),
                        charge("KO", 100, 25), charge("CHIP", 70, 45), energy=45),
                 member("a2", 95, 140, fast(20, 5), charge("NUKE", 100, 50), energy=45),
                 tiny("a3"))
        b = side(member("b1", 65, 100, fast(45)),
                 member("b2", 55, 130, fast(160), charge("END", 120, 50), energy=100),
                 tiny("b3"))
        # CHIP leaves 65 - 51 = 14 HP. A's lead faints to a 30-damage fast.
        # The teammate's 19-damage fast KOs and reaches 45 + 5 = 50 energy.
        # It now has lethal damage and 140 > 130 Attack for CMP against B2.
        result = self.battle(a, b)
        self.assertEqual((result.winner, result.turns), ("a", 6))
        self.assertEqual(result.first_ko_turn, (1, 3))
        self.assertEqual(charge_events(result), [
            "a:charge:CHIP:damage=51:shield=0:effect=0:turn=1",
            "a:charge:NUKE:damage=91:shield=0:effect=0:turn=4",
        ])

    def test_take_a_hit_to_remove_the_shield_for_the_teammate(self):
        a = side(member("a1", 40, 80, fast(40), charge("LOW", 1, 25, stages=(0, -4)),
                        charge("DRAIN", 100, 45), energy=45),
                 member("a2", 50, 140, fast(2, turns=3), charge("FINISH", 160, 60), energy=60),
                 tiny("a3"))
        b = side(member("b1", 14, 90, fast(40, turns=2)),
                 member("b2", 55, 130, fast(160), charge("OHKO", 160, 30), energy=100),
                 tiny("b3"), shields=1)
        # The shield takes 1 HP and the queued fast hits A for 24 on turn two.
        # A has 16 HP to land its 21-damage Fast Attack, then B2 wins CMP
        # against the lead. A2 wins the next CMP and KOs 55 HP with 146 damage.
        # The early fast KO saves B's shield. LOW doubles incoming damage to 47.
        observed = {}
        result = self.battle(a, b, phase_observer=lambda phase, x, y, n:
                        observed.update({n: x.current.combatant.hp}) if phase == "after_tick" else None)
        self.assertEqual((result.winner, result.turns), ("a", 10))
        self.assertEqual((observed[2], result.b.shields), (16, 0))
        self.assertEqual(charge_events(result)[0], "a:charge:DRAIN:damage=1:shield=1:effect=0:turn=1")

    def test_exact_cmp_tie_is_mirrored(self):
        hit = charge("FINISH", 100, 35)
        a = side(member("a1", 40, 100, fast(1, 35), hit), tiny("a2"), tiny("a3"))
        b = side(member("b1", 40, 100, fast(1, 35), hit), tiny("b2"), tiny("b3"))
        # At turn two both have 39 HP. Each neutral charge deals 65
        # and the two one-HP reserves then faint to simultaneous fasts.
        result, mirror = run_battle(a, b), run_battle(b, a)
        self.assertEqual((result.winner, result.turns), (None, 5))
        self.assertEqual((result.a, result.b), (mirror.b, mirror.a))
        assert_team_policy_baselines(self, a, b, result)
        assert_team_policy_baselines(self, b, a, mirror)

    def timing_teams(self):
        a = side(member("a1", 80, 120, fast(1, 30, 2), charge("HIT", 120, 30)),
                 tiny("a2"), tiny("a3"))
        b = side(member("b1", 70, 100, fast(200, turns=4)),
                 member("b2", 110, 100, fast(10)), tiny("b3"))
        return a, b

    def timing_model(self, mode, seed=None):
        module = run_battle.__module__.rpartition(".")[0]
        from importlib import import_module
        return import_module((module + "." if module else "") + "charge_planner").SwitchTiming(mode, seed)

    def test_switch_timing_off_preserves_the_no_model_result(self):
        a, b = self.timing_teams()
        model = self.timing_model("off")
        default = run_battle(a, b)
        self.assertEqual(default, run_battle(a, b, switch_timing_model=model))
        assert_team_policy_baselines(self, a, b, default, switch_timing_model=model)

    def test_compressed_fast_turns_preserve_the_selected_trajectory(self):
        a, b = self.timing_teams()
        expected = run_battle(a, b)
        with patch(run_battle.__module__ + "._quiet_fast_span", return_value=None):
            self.assertEqual(run_battle(a, b), expected)
        assert_team_policy_baselines(self, a, b, expected)

    def assert_early_throw(self, model):
        a, b = self.timing_teams()
        pending = {}
        result = run_battle(a, b, switch_timing_model=model,
                            state_observer=lambda x, y, n: pending.update({n + 1: y.pending_fast}))
        # A reaches 30 energy on t2. B's four-turn fast still has two
        # turns left at t3. A's 94 damage KOs 70 HP before B can switch.
        self.assertEqual(pending[3], 2)
        self.assertEqual(charge_events(result)[0], "a:charge:HIT:damage=94:shield=0:effect=0:turn=3")
        self.assertEqual(result.switch_timing_model, model)
        switches = [event for event in result.events if event.startswith("b:modeled_switch:")]
        self.assertTrue(switches)
        self.assertTrue(all(int(e.rsplit("=", 1)[1]) > 3 for e in switches))
        assert_team_policy_baselines(self, a, b, result, switch_timing_model=model)

    def test_skilled_switch_model_throws_during_long_fast(self):
        self.assert_early_throw(self.timing_model("skilled"))

    def test_seeded_unskilled_switch_model_throws_during_long_fast(self):
        from random import Random
        seed = next(n for n in range(100)
                    if Random(f"{n}:1").randrange(4) != 0 and Random(f"{n}:3").randrange(4) == 0)
        self.assert_early_throw(self.timing_model("unskilled", seed))

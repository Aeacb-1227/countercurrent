from dataclasses import replace
import unittest

try:
    from .battle_state_core import Combatant, Move
    from .execution_inputs import ExecutionInputs, ExecutionProfile
    from .ordinary_team_battle import Member, SideState, run_battle
    from .scenario_policy_battery import Policy
except ImportError:
    from battle_state_core import Combatant, Move
    from execution_inputs import ExecutionInputs, ExecutionProfile
    from ordinary_team_battle import Member, SideState, run_battle
    from scenario_policy_battery import Policy

FAST = Move('FAST', 'normal', 0, energy_gain=10, turns=2)
CHARGE = Move('CHARGE', 'normal', 90, energy_cost=35)
STAY = Policy('outcome_tree', 'cheap', 'throw_ready', 'stay', False, 'a')


def side(prefix, attack=100, energy=35, hp=50):
    return SideState(tuple(Member(Combatant(prefix + str(i), ('normal',), attack, 100, hp, hp,
        energy=energy), FAST, (CHARGE,)) for i in range(3)))


class ExecutionInputTests(unittest.TestCase):
    def test_zero_profile_matches_entire_baseline_trace_and_states(self):
        a, b = side('a', attack=200), side('b')
        baseline = run_battle(a, b, STAY, STAY, chance_seed=5)
        actual = run_battle(a, b, STAY, STAY, chance_seed=5,
                            execution_a=ExecutionProfile(), execution_seed_a=29)
        self.assertEqual(actual, baseline)

    def test_missed_throws_can_change_a_controlled_full_team_winner(self):
        a, b = side('a', attack=200), side('b')
        ideal = run_battle(a, b, STAY, STAY, chance_seed=5)
        missed = run_battle(a, b, STAY, STAY, chance_seed=5,
            execution_a=ExecutionProfile(miss_charge_probability=1), execution_seed_a=5)
        self.assertEqual((ideal.winner, missed.winner), ('a', 'b'))
        self.assertTrue(any(':execution:miss_charge:' in e for e in missed.events))
        self.assertFalse(any(e.startswith('a:charge:') for e in missed.events))

    def test_shield_miss_changes_only_intended_own_shield_input(self):
        policy = replace(STAY, shield='outcome_tree')
        a, b = side('a', energy=0, hp=50), side('b', hp=500)
        # Last-member lethal guarantees an intended tree shield; the input
        # controller alone determines whether that known button is missed.
        a = replace(a, members=(a.current, *(replace(m, combatant=replace(m.combatant, hp=0))
                                           for m in a.members[1:])))
        ideal = run_battle(a, b, policy, STAY, max_turns=1)
        missed = run_battle(a, b, policy, STAY, max_turns=1,
                            execution_a=ExecutionProfile(miss_shield_probability=1))
        self.assertEqual((ideal.a.shields, missed.a.shields), (1, 2))
        self.assertLess(missed.a.current.combatant.hp, ideal.a.current.combatant.hp)
        self.assertEqual(missed.turns, ideal.turns)

    def test_switch_misses_cover_initial_and_zero_turn_post_charge_opportunities(self):
        for switch in ('swap_first', 'after_charge_first'):
            a, b = side('a', energy=35 if switch == 'after_charge_first' else 0, hp=500), side('b', hp=500)
            policy = replace(STAY, switch=switch)
            ideal = run_battle(a, b, policy, STAY, max_turns=1)
            missed = run_battle(a, b, policy, STAY, max_turns=1,
                                execution_a=ExecutionProfile(miss_switch_probability=1))
            with self.subTest(switch=switch):
                self.assertEqual((ideal.a.active, missed.a.active), (1, 0))
                self.assertTrue(any(':execution:miss_switch:' in e for e in missed.events))

    def test_delay_advances_ordinary_fast_actions_and_uses_no_free_turns(self):
        a, b = side('a', attack=200, hp=500), side('b', energy=0, hp=500)
        result = run_battle(a, b, STAY, STAY, max_turns=3,
                           execution_a=ExecutionProfile(charge_delay_turns=2))
        self.assertTrue(any(e.startswith('a:execution:charge_delay:turn=0:until=2') for e in result.events))
        self.assertTrue(any(e.startswith('a:charge:') and e.endswith(':turn=3') for e in result.events))
        self.assertGreater(result.a.current.combatant.energy, 0)
        self.assertEqual(result.turns, 3)

    def test_execution_stream_is_seeded_reproducible_and_separate_from_game_rng(self):
        p = ExecutionProfile(miss_charge_probability=.5)
        a, b = ExecutionInputs(p, 9), ExecutionInputs(p, 9)
        choices_a = [a.charge('C', 0, turn) for turn in range(30)]
        choices_b = [b.charge('C', 0, turn) for turn in range(30)]
        self.assertEqual(choices_a, choices_b)
        self.assertTrue(any(choices_a)); self.assertFalse(all(choices_a))
        # No policy/game/opponent state exists in this input-only interface.
        self.assertFalse(any(hasattr(a, field) for field in ('opponent', 'game_rng', 'policy_view')))

    def test_invalid_profiles_and_seed_shapes_fail_explicitly(self):
        for kwargs in (dict(charge_delay_turns=True), dict(charge_delay_turns=21),
                       dict(miss_charge_probability=float('nan')), dict(miss_switch_probability=2),
                       dict(miss_shield_probability=True), dict(miss_shield_probability=[])):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                ExecutionProfile(**kwargs)
        for seed in (True, -1, '0'):
            with self.assertRaises(ValueError): ExecutionInputs(ExecutionProfile(), seed)


if __name__ == '__main__':
    unittest.main()

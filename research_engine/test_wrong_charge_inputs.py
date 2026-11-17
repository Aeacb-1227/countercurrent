"""Controlled input-error checks; none of these rates are measured human data."""
from dataclasses import replace
import unittest

from battle_state_core import Combatant, Move, MEGA_BONUS
from execution_inputs import ExecutionInputs, ExecutionProfile
from ordinary_team_battle import Member, SideState, run_battle
from scenario_policy_battery import Policy
from test_shield_tree import scripted_battle as run_battle
from special_mechanics_state import MorpekoState


FAST = Move('F', 'normal', 5, energy_gain=10, turns=2)
WEAK = Move('WEAK', 'normal', 1, energy_cost=30)
NUKE = Move('NUKE', 'normal', 100, energy_cost=60)
STAY = Policy('outcome_tree', 'cheap', 'throw_ready', 'stay', False, 'a')
WRONG = ExecutionProfile(wrong_charge_probability=1)


def side(prefix, moves=(WEAK, NUKE), *, hp=50, attack=100, energy=0):
    return SideState(tuple(Member(Combatant(prefix + str(i), ('normal',), attack, 100,
        hp, hp, energy=energy), FAST, moves) for i in range(3)), shields=0)


class WrongChargeControllerTests(unittest.TestCase):
    def test_probabilities_reject_nonfinite_boolean_and_non_numeric_values(self):
        for bad in (True, float('nan'), float('inf'), -.1, 1.1, [], '0.1'):
            with self.subTest(value=bad), self.assertRaises(ValueError):
                ExecutionProfile(wrong_charge_probability=bad)

    def test_seeded_alternative_selection_uses_only_own_ready_ids(self):
        left, right = ExecutionInputs(WRONG, 7), ExecutionInputs(WRONG, 7)
        a = [left.charged_move('INTENT', ('INTENT', 'X', 'Y'), 0, turn) for turn in range(40)]
        b = [right.charged_move('INTENT', ('Y', 'INTENT', 'X'), 0, turn) for turn in range(40)]
        self.assertEqual(a, b)
        self.assertEqual(set(a), {'X', 'Y'})
        self.assertEqual(left.drain(), right.drain())
        self.assertFalse(any(hasattr(left, name) for name in ('opponent', 'game_rng', 'policy_view')))

    def test_no_alternative_or_no_throw_does_not_draw_or_invent_an_input(self):
        controller = ExecutionInputs(WRONG, 5)
        untouched = ExecutionInputs(WRONG, 5)
        self.assertEqual(controller.charged_move('ONLY', ('ONLY',), 0, 0), 'ONLY')
        self.assertIsNone(controller.charged_move(None, ('ONLY', 'OTHER'), 0, 1))
        self.assertEqual(controller.drain(), [])
        self.assertEqual(controller.rng.getstate(), untouched.rng.getstate())

    def test_misses_and_delays_precede_wrong_button_sampling(self):
        missed = ExecutionInputs(replace(WRONG, miss_charge_probability=1), 4)
        self.assertIsNone(missed.charged_move('C', ('C', 'N'), 0, 0))
        self.assertEqual(missed.drain(), ['execution:miss_charge:turn=0'])
        delayed = ExecutionInputs(replace(WRONG, charge_delay_turns=2), 4)
        self.assertIsNone(delayed.charged_move('C', ('C', 'N'), 0, 0))
        self.assertIsNone(delayed.charged_move('C', ('C', 'N'), 0, 1))
        self.assertEqual(delayed.charged_move('C', ('C', 'N'), 0, 2), 'N')
        self.assertEqual(delayed.drain(), [
            'execution:charge_delay:turn=0:until=2',
            'execution:wrong_charge:turn=2:intended=C:actual=N'])
        self.assertIsNone(delayed.pending_charge)

    def test_malformed_or_unaffordable_intent_fails_before_mutating_controller(self):
        controller = ExecutionInputs(replace(WRONG, charge_delay_turns=2), 4)
        for intended, ready in (('C', ['C']), ('C', ('C', 'C')), ('C', ('N',)),
                                ('C', (True,)), (True, ('C',))):
            with self.subTest(intended=intended, ready=ready), self.assertRaises(ValueError):
                controller.charged_move(intended, ready, 0, 0)
        self.assertEqual(controller.drain(), [])
        self.assertIsNone(controller.pending_charge)


class WrongChargeBattleTests(unittest.TestCase):
    def test_zero_profile_preserves_two_move_traces_and_both_terminal_states(self):
        a, b = side('a', hp=200), side('b', hp=200, attack=80)
        ideal = run_battle(a, b, STAY, STAY, chance_seed=3)
        zero = run_battle(a, b, STAY, STAY, chance_seed=3,
            execution_a=ExecutionProfile(), execution_b=ExecutionProfile())
        self.assertEqual(ideal, zero)

    def test_wrong_button_can_turn_an_ideal_full_team_win_into_a_loss(self):
        b = side('b', moves=(NUKE,), attack=70)
        a = side('a')
        for commitment in ({'charge_allowlists_a': (('NUKE',),) * 3},
                           {'charge_phases_a': ((('NUKE',), ('NUKE',)),) * 3}):
            with self.subTest(commitment=commitment):
                ideal = run_battle(a, b, STAY, STAY, chance_seed=0, **commitment)
                wrong = run_battle(a, b, STAY, STAY, chance_seed=0,
                                   execution_a=WRONG, **commitment)
                self.assertEqual((ideal.winner, wrong.winner), ('a', 'b'))
                self.assertTrue(any(':execution:wrong_charge:' in event for event in wrong.events))
                self.assertTrue(any(event.startswith('a:charge:WEAK:') for event in wrong.events))
                self.assertTrue(all(member.charged == (WEAK, NUKE) for member in wrong.a.members))
                self.assertFalse(wrong.eligible_for_strategic_ranking)

    def test_single_equipped_move_is_unaffected_even_at_probability_one(self):
        a, b = side('a', moves=(NUKE,)), side('b', moves=(NUKE,), attack=70)
        plain = run_battle(a, b, STAY, STAY, chance_seed=0)
        wrong = run_battle(a, b, STAY, STAY, chance_seed=0, execution_a=WRONG)
        self.assertEqual(plain, wrong)

    def test_unaffordable_second_move_is_never_pressed(self):
        a, b = side('a', hp=500, energy=30), side('b', hp=500)
        plain = run_battle(a, b, STAY, STAY, max_turns=1)
        wrong = run_battle(a, b, STAY, STAY, max_turns=1, execution_a=WRONG)
        self.assertEqual(plain, wrong)
        self.assertEqual(wrong.a.current.combatant.energy, 0)

    def test_wrong_move_spends_its_actual_cost_on_either_side(self):
        a, b = side('a', hp=1000, energy=100), side('b', hp=1000, energy=100, attack=80)
        record = run_battle(a, b, STAY, STAY, max_turns=1,
                            execution_a=WRONG, execution_b=WRONG)
        for label, state in (('a', record.a), ('b', record.b)):
            self.assertEqual(state.current.combatant.energy, 40)
            self.assertTrue(any(event.startswith(label + ':charge:NUKE:') for event in record.events))
            self.assertTrue(any(event.startswith(label + ':execution:wrong_charge:') for event in record.events))

    def test_hidden_opponent_changes_do_not_change_the_initial_error_sample(self):
        extra = Move('OTHER', 'normal', 50, energy_cost=35)
        b = side('b', hp=1000)
        # Three ordinary slots are unsupported; use a source-shaped Mega third
        # button to exercise a genuine three-button choice without hidden reads.
        extra = replace(extra, is_mega_move=True)
        a = side('a', moves=(WEAK, NUKE), hp=1000, energy=100)
        a = a.replace_member(replace(a.current, charged=(WEAK, NUKE, extra),
                                     mega_third_enabled=True, mega_move_multiplier=MEGA_BONUS[-1]))
        secret = b.replace_member(replace(b.current,
            combatant=replace(b.current.combatant, attack=999, defense=999, energy=10)))
        errors = []
        for opposing, seed in ((b, 0), (secret, 999)):
            record = run_battle(a, opposing, STAY, STAY, max_turns=1,
                                execution_a=WRONG, execution_seed_a=17, chance_seed=seed)
            errors.append([event for event in record.events if ':execution:wrong_charge:' in event])
        self.assertEqual(errors[0], errors[1])
        self.assertEqual(len(errors[0]), 1)

    def test_wrong_move_uses_morpekos_current_aura_wheel_button(self):
        electric = Move('AURA_WHEEL_ELECTRIC', 'electric', 50, energy_cost=45)
        dark = replace(electric, move_id='AURA_WHEEL_DARK', move_type='dark')
        a = side('a', moves=(WEAK, electric), hp=1000, energy=100)
        active = replace(a.current, special_state=MorpekoState('hangry'), aura_wheel_dark=dark)
        a = a.replace_member(active)
        record = run_battle(a, side('b', hp=1000), STAY, STAY, max_turns=1, execution_a=WRONG)
        self.assertEqual(record.a.members[0].combatant.energy, 55)
        self.assertTrue(any(event.startswith('a:charge:AURA_WHEEL_DARK:') for event in record.events))
        self.assertTrue(any(':actual=AURA_WHEEL_DARK' in event for event in record.events))

    def test_automatic_mega_button_is_an_equipped_affordable_alternative(self):
        extra = Move('MEGA_PLUS', 'normal', 55, energy_cost=35, is_mega_move=True)
        a = side('a', moves=(WEAK,), hp=1000, energy=100)
        a = a.replace_member(replace(a.current, charged=(WEAK, extra), mega_third_enabled=True,
                                     mega_move_multiplier=MEGA_BONUS[-1]))
        record = run_battle(a, side('b', hp=1000), STAY, STAY, max_turns=1, execution_a=WRONG)
        self.assertEqual(record.a.members[0].combatant.energy, 65)
        self.assertTrue(any(event.startswith('a:charge:MEGA_PLUS:') for event in record.events))


if __name__ == '__main__':
    unittest.main()

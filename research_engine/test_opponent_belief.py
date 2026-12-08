"""Versioned public-history beliefs and opt-in action scores. Synthetic only."""
from dataclasses import FrozenInstanceError, replace
import unittest
from unittest.mock import patch

import ordinary_team_battle

from battle_state_core import Combatant, Move
from observable_policy import OwnMember, PolicyView
from opponent_belief import belief_from_public_snapshot, choose_belief_action
from ordinary_team_battle import Member, SideState, run_battle
from public_battle_history import PublicHistory
from scenario_policy_battery import Policy, policies

FAST = Move('FAST', 'normal', 1, energy_gain=1, turns=1)
NUKE = Move('NUKE', 'normal', 1000, energy_cost=90)
BASE = Policy('preserve', 'cheap', 'throw_ready', 'stay', False, 'a')
BELIEF = replace(BASE, charge='belief_action', switch='belief_action', replacement='typed_pressure')


def member(name, hp, maximum, *, charge=NUKE, energy=0, fast=FAST, types=('normal',)):
    return Member(Combatant(name, types, 100, 100, maximum, hp, energy=energy), fast, (charge,))


def catch_history():
    history = PublicHistory()
    history.observe_active('low', ('normal',), (1, 2), 2, 0)
    history.observe_voluntary_switch(0)
    history.observe_active('healthy', ('normal',), (80, 81), 2, 0)
    return history


def charged_catch_history():
    history = catch_history()
    history.observe_fast('SEEN_FAST', 50, 90)
    history.observe_fast('SEEN_FAST', 50, 91)
    return history


class BeliefTests(unittest.TestCase):
    def test_belief_is_versioned_and_does_not_invent_hidden_facts(self):
        history = charged_catch_history()
        early = belief_from_public_snapshot(history.snapshot(91))
        history.observe_charge('SEEN_CHARGE', 40, 92)
        later = belief_from_public_snapshot(history.snapshot(92))
        self.assertEqual(early.schema_version, 1)
        self.assertEqual(early.proven_charged_move_ids, ())
        self.assertEqual(later.energy_range, (60, 60))
        self.assertEqual(later.proven_charged_move_ids, ('SEEN_CHARGE',))
        self.assertTrue(later.unseen_charged_moves_possible)
        self.assertGreaterEqual(later.unseen_backline_count, 0)
        self.assertIn('unseen_charged_move_identities', later.unknown_not_invented)
        self.assertEqual(early.proven_charged_move_ids, ())
        with self.assertRaises(FrozenInstanceError):
            later.energy_range = (0, 0)
        with self.assertRaises(TypeError):
            belief_from_public_snapshot(object())

    def test_positive_catch_waits_once_and_a_proven_charge_throws_instead(self):
        ready = OwnMember(('normal',), 300, 400, 90, FAST, (NUKE,))
        waiting = choose_belief_action(PolicyView(
            (ready,), 0, ('normal',), 0, own_switch_ready=True,
            public_opponent=charged_catch_history().snapshot(91)))
        self.assertEqual(waiting.chosen.reason, 'wait_for_available_catch')
        self.assertEqual(waiting.response_regime, 'available_catch')
        history = charged_catch_history()
        history.observe_charge('SEEN_CHARGE', 40, 92)
        racing = choose_belief_action(PolicyView(
            (ready,), 0, ('normal',), 0, own_switch_ready=True,
            public_opponent=history.snapshot(92)))
        self.assertEqual(racing.chosen.kind, 'throw')
        self.assertEqual(racing.chosen.reason, 'throw_answers_proven_charge')
        delayed = choose_belief_action(PolicyView(
            (ready,), 0, ('normal',), 0, own_switch_ready=True,
            public_opponent=charged_catch_history().snapshot(91)), already_delayed=True)
        self.assertEqual(delayed.chosen.kind, 'throw')

    def test_uncertain_cooldown_low_hp_and_energy_cap_do_not_wait(self):
        ready = OwnMember(('normal',), 300, 400, 90, FAST, (NUKE,))
        unknown = PublicHistory()
        unknown.observe_active('low', ('normal',), (1, 2), 2, 0)
        unknown.observe_active('healthy', ('normal',), (80, 81), 2, 0)
        decision = choose_belief_action(PolicyView(
            (ready,), 0, ('normal',), 0, own_switch_ready=True,
            public_opponent=unknown.snapshot(0)))
        self.assertEqual(decision.belief.opponent_catch, 'uncertain')
        self.assertNotEqual(decision.chosen.kind, 'wait')
        locked = catch_history().snapshot(10)
        self.assertEqual(belief_from_public_snapshot(locked).opponent_catch, 'impossible')
        low = choose_belief_action(PolicyView(
            (replace(ready, hp=100),), 0, ('normal',), 0, own_switch_ready=True,
            public_opponent=charged_catch_history().snapshot(91)))
        capped = choose_belief_action(PolicyView(
            (replace(ready, energy=100),), 0, ('normal',), 0, own_switch_ready=True,
            public_opponent=charged_catch_history().snapshot(91)))
        self.assertNotEqual(low.chosen.kind, 'wait')
        self.assertNotEqual(capped.chosen.kind, 'wait')

    def test_farm_pivot_and_own_catch_are_scored_without_a_human_rate(self):
        history = PublicHistory()
        history.observe_active('opp', ('grass',), (80, 81), 3, 0)
        weak = Move('WATER', 'water', 50, energy_cost=40)
        strong = Move('FIRE', 'fire', 50, energy_cost=55)
        farm_fast = Move('FAST10', 'normal', 1, energy_gain=10, turns=1)
        farm = choose_belief_action(PolicyView(
            (OwnMember(('normal',), 100, 100, 40, farm_fast, (weak, strong)),), 0,
            ('grass',), 0, own_switch_ready=True, public_opponent=history.snapshot(0)))
        self.assertEqual(farm.chosen.reason, 'bank_better_move')
        fire = PublicHistory()
        fire.observe_active('opp', ('fire',), (100, 100), 1, 0)
        grass_fast = Move('GRASS', 'grass', 8, energy_gain=10, turns=1)
        water_fast = Move('WATER', 'water', 8, energy_gain=10, turns=1)
        pivot = choose_belief_action(PolicyView((
            OwnMember(('grass',), 100, 100, 0, grass_fast, (NUKE,)),
            OwnMember(('water',), 100, 100, 0, water_fast, (NUKE,)),
            OwnMember(('normal',), 0, 100, 0, FAST, (NUKE,)),
        ), 0, ('fire',), 0, own_switch_ready=True, public_opponent=fire.snapshot(0)))
        self.assertEqual(pivot.chosen.kind, 'pivot')
        self.assertEqual(pivot.chosen.switch_to, 1)
        proven = charged_catch_history()
        proven.observe_charge('SEEN_CHARGE', 40, 92)
        sac = OwnMember(('normal',), 1, 100, 0, FAST, (NUKE,))
        caught = choose_belief_action(PolicyView(
            (OwnMember(('normal',), 100, 100, 0, FAST, (NUKE,)), sac), 0,
            ('normal',), 0, own_switch_ready=True, public_opponent=proven.snapshot(92)))
        self.assertEqual(caught.chosen.reason, 'catch_on_proven_charge')
        self.assertFalse(any(action.reason == 'human_probability' for action in caught.legal_actions))

    def test_hidden_state_does_not_change_the_first_belief_or_make_it_an_oracle(self):
        dead = member('dead', 0, 100)
        own = SideState((member('own', 400, 400, energy=90), dead,
                         member('dead2', 0, 100)), shields=0)
        visible = SideState((member('visible', 200, 200),
                             member('unseen', 100, 100), dead), shields=0)
        changed = replace(visible, members=(replace(visible.current,
            combatant=replace(visible.current.combatant, attack=999, defense=1, energy=100),
            fast=replace(FAST, move_id='SECRET_FAST', move_type='fire'),
            charged=(replace(NUKE, move_id='SECRET_CHARGE'),)),
            member('different', 50, 100, types=('ghost',), energy=75), dead))
        decisions = []
        for opposing in (visible, changed):
            with patch.object(ordinary_team_battle, 'choose_belief_action',
                              wraps=choose_belief_action) as scorer:
                record = run_battle(own, opposing, BELIEF, BASE, max_turns=1)
                scorer.assert_called_once()
                view = scorer.call_args.args[0]
                decisions.append(choose_belief_action(view, **scorer.call_args.kwargs))
            self.assertTrue(any(event.startswith('a:belief_action:throw:')
                                for event in record.events))
        self.assertEqual(decisions[0], decisions[1])
        self.assertEqual(decisions[0].chosen.move_id, NUKE.move_id)
        self.assertEqual(decisions[0].belief.energy_range, (0, 100))
        self.assertEqual(decisions[0].belief.unseen_backline_count, 1)
        self.assertEqual(record.oracle_assumptions, ())
        self.assertFalse(record.eligible_for_strategic_ranking)
        self.assertNotIn('belief_action', {policy.charge for policy in policies()})

    def test_full_team_belief_can_win_or_lose_the_same_public_catch_window(self):
        dead = member('dead', 0, 100)
        own = SideState((member('own', 400, 400), dead, member('dead2', 0, 100)), shields=0)
        caught = SideState((member('low', 1, 100),
                            member('healthy', 200, 200, charge=replace(NUKE, energy_cost=100)),
                            member('other-dead', 0, 100)), shields=0)
        opponent = replace(BASE, switch='sacrifice')
        immediate = run_battle(own, caught, BASE, opponent, max_turns=300)
        guarded = run_battle(own, caught, BELIEF, opponent, max_turns=300)
        self.assertEqual(immediate.winner, 'b')
        self.assertEqual(guarded.winner, 'a')
        self.assertTrue(any('a:belief_action:wait:' in event for event in guarded.events))
        self.assertEqual(guarded.oracle_assumptions, ())
        self.assertFalse(guarded.eligible_for_strategic_ranking)
        racing = SideState((member('low', 1, 100),
                            member('healthy', 200, 200, charge=replace(NUKE, energy_cost=100), energy=11),
                            member('other-dead', 0, 100)), shields=0)
        thrown = run_battle(own, racing, BASE, opponent, max_turns=300)
        waited = run_battle(own, racing, BELIEF, opponent, max_turns=300)
        self.assertEqual(thrown.winner, 'a')
        self.assertEqual(waited.winner, 'b')
        self.assertTrue(any('a:belief_action:wait:' in event for event in waited.events))


if __name__ == '__main__':
    unittest.main()

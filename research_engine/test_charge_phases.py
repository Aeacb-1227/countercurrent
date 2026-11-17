"""Shield-phase move commitments are action constraints, not optimal play.

A cheap policy with both attacks spends the weak move after shields are gone.
Nuke-only also loses this fixture, because the first nuke is shielded and the
third KO arrives too late. Using the weak move only while a shield or Disguise
remains, then the nuke, wins. That is one declared phase pair, not a search
over bait counts or human decisions.
"""
import unittest
from dataclasses import replace

from battle_state_core import Combatant, Move
from charge_phases import active_allowlists, uses_shielded_moves
from ordinary_team_battle import Member, SideState, run_battle
from scenario_policy_battery import Policy
from test_shield_tree import scripted_battle
from special_mechanics_state import MimikyuState

FAST_A = Move('F', 'normal', 1, energy_gain=25, turns=1)
FAST_B = Move('G', 'normal', 3, energy_gain=1, turns=1)
WEAK = Move('W', 'normal', 1, energy_cost=25)
NUKE = Move('N', 'normal', 70, energy_cost=75)
SLOW = Move('S', 'normal', 1, energy_cost=100)
OTHER = Move('Z', 'normal', 1, energy_cost=80)
CHEAP = Policy('outcome_tree', 'cheap', 'throw_ready', 'stay', False, 'a')


def side(prefix, charged, fast, *, hp, attack, shields, special=None):
    members = tuple(Member(
        Combatant(prefix + str(i), ('fire',), attack, 100, hp, hp), fast, charged,
        special_state=special if i == 0 else None) for i in range(3))
    return SideState(members, shields=shields)


def phases(*pairs):
    return tuple(pairs)


def battle(a_charged, a_phases=None, *, allow=None, b_charged=(SLOW,), b_special=None, b_shields=1,
           policy=CHEAP, max_turns=80):
    a = side('a', a_charged, FAST_A, hp=40, attack=160, shields=0)
    b = side('b', b_charged, FAST_B, hp=20, attack=350, shields=b_shields, special=b_special)
    return scripted_battle(a, b, policy, CHEAP, chance_seed=0, shield_b=True, max_turns=max_turns,
                      charge_phases_a=a_phases, charge_allowlists_a=allow)


def own_charges(record):
    return [event.split(':')[2] for event in record.events if event.startswith('a:charge:')]


class ChargePhaseTests(unittest.TestCase):
    def test_public_phase_rule_is_shields_disguise_or_no_living_target(self):
        self.assertTrue(uses_shielded_moves(1, False, True))
        self.assertTrue(uses_shielded_moves(0, True, True))
        self.assertTrue(uses_shielded_moves(0, False, False))
        self.assertFalse(uses_shielded_moves(0, False, True))
        commitment = ((('W',), ('N',)), (('N',), ('W',)), (('W', 'N'), ('N',)))
        self.assertEqual(active_allowlists(commitment, shields=2, disguise_intact=False, opponent_alive=True),
                         (('W',), ('N',), ('W', 'N')))
        self.assertEqual(active_allowlists(commitment, shields=0, disguise_intact=False, opponent_alive=True),
                         (('N',), ('W',), ('N',)))
        with self.assertRaises(ValueError):
            uses_shielded_moves(True, False, True)

    def test_added_move_loses_under_cheap_policy_and_static_extremes_also_lose(self):
        both = battle((WEAK, NUKE))
        nuke = battle((NUKE,))
        weak = battle((WEAK,))
        full = battle((WEAK, NUKE), phases((('W', 'N'), ('W', 'N')), (('W', 'N'), ('W', 'N')), (('W', 'N'), ('W', 'N'))))
        bait = battle((WEAK, NUKE), phases((('W',), ('N',)), (('W',), ('N',)), (('W',), ('N',))))
        self.assertEqual([both.winner, nuke.winner, weak.winner, full.winner, bait.winner],
                         ['b', 'b', 'b', 'b', 'a'])
        self.assertEqual(own_charges(both), ['W'] * len(own_charges(both)))
        self.assertEqual(own_charges(bait)[:4], ['W', 'N', 'N', 'N'])
        self.assertEqual(both.events, full.events)
        inherited = battle((WEAK, NUKE), allow=(('N',),) * 3)
        nuke_phase = battle((WEAK, NUKE), phases((('N',), ('N',)), (('N',), ('N',)), (('N',), ('N',))))
        self.assertEqual(inherited.events, nuke_phase.events)
        self.assertEqual((inherited.winner, nuke.winner), ('b', 'b'))
        self.assertTrue(all(member.charged == (WEAK, NUKE) for member in bait.a.members))

    def test_other_phase_pairs_can_lose_and_hidden_moves_do_not_change_the_phase(self):
        bad = battle((WEAK, NUKE), phases((('N',), ('W',)), (('N',), ('W',)), (('N',), ('W',))))
        weak_phase = battle((WEAK, NUKE), phases((('W',), ('W',)), (('W',), ('W',)), (('W',), ('W',))))
        self.assertEqual((bad.winner, weak_phase.winner), ('b', 'b'))
        self.assertEqual(own_charges(bad)[0], 'N')
        self.assertEqual(own_charges(weak_phase), ['W'] * len(own_charges(weak_phase)))
        bait = phases((('W',), ('N',)), (('W',), ('N',)), (('W',), ('N',)))
        first = battle((WEAK, NUKE), bait, b_charged=(SLOW,), max_turns=3)
        hidden = battle((WEAK, NUKE), bait, b_charged=(OTHER,), max_turns=3)
        self.assertEqual(own_charges(first), own_charges(hidden))
        self.assertEqual(own_charges(first), ['W'])

    def test_intact_disguise_uses_the_shielded_subset_with_zero_shields(self):
        record = battle((WEAK, NUKE), phases((('W',), ('N',)), (('W',), ('N',)), (('W',), ('N',))),
                        b_special=MimikyuState(), b_shields=0, policy=replace(CHEAP, shield='outcome_tree'),
                        max_turns=8)
        self.assertEqual(own_charges(record)[:2], ['W', 'N'])
        self.assertTrue(any('disguise_busted=1' in event for event in record.events))

    def test_phase_pairs_stay_with_member_slots_through_a_switch(self):
        record = battle((WEAK, NUKE), phases((('W',), ('W',)), (('N',), ('N',)), (('W',), ('W',))),
                        policy=replace(CHEAP, switch='swap_first'), max_turns=8)
        self.assertTrue(any(event.startswith('a:swap:1') for event in record.events))
        self.assertEqual(own_charges(record)[0], 'N')

    def test_malformed_phases_fail_before_observation(self):
        a = side('a', (WEAK, NUKE), FAST_A, hp=40, attack=160, shields=0)
        b = side('b', (SLOW,), FAST_B, hp=20, attack=350, shields=1)
        for bad in ((('W',),) * 3, ((('W', 'W'), ('N',)),) * 3, ((('missing',), ('N',)),) * 3,
                    ((('W',), ('N',)),)):
            seen = []
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    run_battle(a, b, CHEAP, CHEAP, charge_phases_a=bad,
                               state_observer=lambda *args: seen.append(args))
                self.assertEqual(seen, [])
        seen = []
        with self.assertRaises(ValueError):
            run_battle(a, b, CHEAP, CHEAP, charge_phases_a=((('W',), ('N',)),) * 3,
                       charge_allowlists_a=(('N',),) * 3,
                       state_observer=lambda *args: seen.append(args))
        self.assertEqual(seen, [])


if __name__ == '__main__':
    unittest.main()

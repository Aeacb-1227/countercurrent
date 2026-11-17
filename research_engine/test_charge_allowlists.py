import unittest
from dataclasses import replace

from battle_state_core import Combatant, Move
from ordinary_team_battle import Member, SideState, run_battle
from scenario_policy_battery import Policy
from test_shield_tree import scripted_battle as run_battle

FAST = Move('F', 'normal', 5, energy_gain=10, turns=2)
WEAK = Move('C', 'normal', 1, energy_cost=30)
NUKE = Move('N', 'normal', 100, energy_cost=60)
POLICY = Policy('outcome_tree', 'cheap', 'throw_ready', 'stay', False, 'a')


def side(prefix, charged=(WEAK, NUKE), *, hp=50, attack=100):
    return SideState(tuple(Member(Combatant(prefix + str(i), ('normal',), attack, 100, hp, hp),
                                  FAST, charged) for i in range(3)), shields=0)


class ChargeAllowlistTests(unittest.TestCase):
    def test_explicit_full_allowlists_preserve_every_event_and_state(self):
        a, b = side('a', hp=90), side('b', hp=90)
        for charge, farm, switch in (('cheap', 'throw_ready', 'stay'),
                                     ('expensive', 'overfarm_one', 'after_charge_first'),
                                     ('typed_pressure', 'throw_ready', 'revealed_matchup')):
            p = replace(POLICY, charge=charge, farm=farm, switch=switch)
            plain = run_battle(a, b, p, p, chance_seed=4)
            masked = run_battle(a, b, p, p, chance_seed=4,
                                charge_allowlists_a=(('C', 'N'),) * 3,
                                charge_allowlists_b=(('C', 'N'),) * 3)
            self.assertEqual(plain, masked)

    def test_ignored_move_reproduces_single_move_actions_and_combatants(self):
        for charge in ('cheap', 'expensive', 'typed_pressure'):
            for farm in ('throw_ready', 'overfarm_one'):
                with self.subTest(charge=charge, farm=farm):
                    p = replace(POLICY, charge=charge, farm=farm)
                    b = side('b', charged=(NUKE,), attack=70)
                    small = run_battle(side('a', charged=(NUKE,)), b, p, POLICY, chance_seed=0)
                    richer = run_battle(side('a'), b, p, POLICY, chance_seed=0,
                                        charge_allowlists_a=(('N',),) * 3)
                    self.assertEqual((small.winner, small.reason, small.turns, small.events),
                                     (richer.winner, richer.reason, richer.turns, richer.events))
                    self.assertEqual([m.combatant for m in small.a.members],
                                     [m.combatant for m in richer.a.members])
                    self.assertEqual(small.b, richer.b)
                    self.assertTrue(all(m.charged == (WEAK, NUKE) for m in richer.a.members))

    def test_added_move_can_lose_under_same_policy_without_hurting_restricted_strategy(self):
        b = side('b', charged=(NUKE,), attack=70)
        restricted = run_battle(side('a', charged=(NUKE,)), b, POLICY, POLICY, chance_seed=0)
        fixed = run_battle(side('a'), b, POLICY, POLICY, chance_seed=0)
        inherited = run_battle(side('a'), b, POLICY, POLICY, chance_seed=0,
                              charge_allowlists_a=(('N',),) * 3)
        self.assertEqual((restricted.winner, fixed.winner, inherited.winner), ('a', 'b', 'a'))
        self.assertEqual(restricted.events, inherited.events)
        self.assertNotEqual(fixed.events, inherited.events)

    def test_slot_allowlists_stay_with_members_through_switches(self):
        a = side('a', hp=150)
        p = replace(POLICY, switch='swap_first')
        r = run_battle(a, side('b', hp=150), p, POLICY, chance_seed=0,
                       charge_allowlists_a=(('N',), ('C',), ('N',)))
        self.assertTrue(any(e.startswith('a:swap:1') for e in r.events))
        # Compare to physically restricted member slots, including switch/faint transitions.
        members = tuple(replace(m, charged=(NUKE,) if i != 1 else (WEAK,)) for i, m in enumerate(a.members))
        baseline = run_battle(replace(a, members=members), side('b', hp=150), p, POLICY, chance_seed=0)
        self.assertEqual(r.events, baseline.events)
        self.assertEqual((r.winner, r.turns), (baseline.winner, baseline.turns))

    def test_malformed_or_unequipped_allowlists_fail_before_observation(self):
        for bad in ([['N']] * 3, (('N',),), ((), ('N',), ('N',)),
                    (('N', 'N'),) * 3, ((True,),) * 3, (('missing',),) * 3):
            seen = []
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                run_battle(side('a'), side('b'), POLICY, POLICY,
                           charge_allowlists_a=bad, state_observer=lambda *args: seen.append(args))
            self.assertEqual(seen, [])


if __name__ == '__main__':
    unittest.main()

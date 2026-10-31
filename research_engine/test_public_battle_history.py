"""Public-history and conditional catch-guard invariants; synthetic evidence."""
from dataclasses import FrozenInstanceError, fields, replace
import unittest

from battle_state_core import Combatant, Move
from observable_policy import OwnMember, PolicyView, choose_catch_guard, choose_charge
from ordinary_team_battle import Member, SideState, run_battle
from public_battle_history import PublicHistory, PublicMember, catch_candidates
from scenario_policy_battery import Policy

FAST = Move('FAST', 'normal', 1, energy_gain=1, turns=1)
NUKE = Move('NUKE', 'normal', 1000, energy_cost=90)
BASE = Policy('preserve', 'cheap', 'throw_ready', 'stay', False, 'a')
GUARD = replace(BASE, charge='catch_guard')


def context():
    h = PublicHistory()
    h.observe_active('low', ('normal',), (1, 2), 2, 0)
    h.observe_voluntary_switch(0)
    h.observe_active('healthy', ('normal',), (60, 61), 2, 1)
    return h


def view(**own_changes):
    own = OwnMember(('normal',), 300, 400, 90, FAST, (NUKE,))
    return PolicyView((replace(own, **own_changes),), 0, ('normal',), 0,
                      public_opponent=context().snapshot(90))


def member(name, hp, maximum, *, charge=NUKE, energy=0):
    return Member(Combatant(name, ('normal',), 100, 100, maximum, hp, energy=energy), FAST, (charge,))


class PublicHistoryTests(unittest.TestCase):
    def test_unknown_energy_stays_a_range_and_seen_moves_update_it(self):
        h = context()
        before = h.snapshot(1)
        self.assertEqual(before.members[1].energy_range, (0, 100))
        h.observe_fast('SEEN_FAST', 10, 2)
        h.observe_charge('SEEN_CHARGE', 40, 2)
        self.assertEqual(h.snapshot(2).members[1].energy_range, (0, 60))
        self.assertEqual(before.members[1].charged_moves_seen, ())
        with self.assertRaises(FrozenInstanceError):
            before.members[0].species_id = 'future'

    def test_first_sighting_not_original_hidden_array_order(self):
        h = PublicHistory()
        h.observe_active('low', ('normal',), (1, 2), 3, 0)
        h.observe_active('healthy', ('normal',), (60, 61), 3, 1)
        old = h.snapshot(1)
        self.assertEqual([m.species_id for m in old.members], ['low', 'healthy'])
        h.observe_active('third', ('ghost',), (100, 100), 3, 3)
        self.assertEqual(len(old.members), 2)
        self.assertEqual(h.snapshot(3).members[2].seen_index, 2)

    def test_known_locked_unknown_and_expired_cooldowns_are_distinct(self):
        h = context()
        self.assertEqual(h.snapshot(2).switch_remaining_range, (88, 88))
        self.assertFalse(catch_candidates(h.snapshot(2)))
        self.assertEqual(catch_candidates(h.snapshot(90)), (0,))
        unknown = PublicHistory()
        self.assertEqual(unknown.snapshot(0).switch_remaining_range, (0, 90))
        self.assertEqual(unknown.snapshot(90).switch_remaining_range, (0, 0))

    def test_fainted_catcher_and_inconsistent_or_mutable_input_fail_closed(self):
        h = context()
        h.observe_active('low', ('normal',), (0, 0), 1, 90)
        h.observe_active('healthy', ('normal',), (60, 61), 1, 90)
        self.assertFalse(catch_candidates(h.snapshot(90)))
        with self.assertRaises(ValueError):
            h.observe_active('low', ('normal',), (5, 6), 2, 91)
        with self.assertRaises(ValueError):
            h.snapshot(89)
        with self.assertRaises(ValueError):
            PublicMember(0, 'x', ['normal'], (10, 11), 0)

    def test_guard_has_a_bounded_wait_and_urgency_controls(self):
        current = view()
        self.assertIsNone(choose_catch_guard(current))
        self.assertEqual(choose_catch_guard(current, already_delayed=True), NUKE)
        self.assertEqual(choose_catch_guard(view(hp=100)), NUKE)
        self.assertEqual(choose_catch_guard(view(energy=99)), NUKE)
        self.assertEqual(choose_catch_guard(replace(current, public_opponent=None)), NUKE)

    def test_rejected_observation_does_not_partly_advance_the_history(self):
        h = context()
        before = h.snapshot(1)
        with self.assertRaises(ValueError):
            h.observe_fast('BAD', -1, 80)
        with self.assertRaises(ValueError):
            h.observe_active('x', ['normal'], (10, 11), 2, 80)
        with self.assertRaises(ValueError):
            h.observe_active('healthy', ('normal',), (60, 61), 3, 80)
        with self.assertRaises(ValueError):
            h.observe_active('healthy', ('normal',), (60, 61), 0, 80)
        self.assertEqual(h.snapshot(1), before)

    def test_high_level_mega_power_affects_proxy_without_mutating_the_attack(self):
        extra = Move('MEGA', 'normal', 55, energy_cost=35, is_mega_move=True)
        ordinary = Move('ORDINARY', 'normal', 80, energy_cost=40)
        own = OwnMember(('normal',), 100, 100, 100, FAST, (extra, ordinary), 1.3)
        choice = choose_charge(PolicyView((own,), 0, ('normal',), 0))
        self.assertEqual(choice, extra)
        self.assertEqual(choice.power, 55)  # Damage applies its own multiplier exactly once.

    def test_full_team_guard_can_avoid_a_non_oracle_sacrifice_catch(self):
        dead = member('dead', 0, 100)
        a = SideState((member('own', 400, 400), dead, member('dead2', 0, 100)), shields=0)
        b = SideState((member('low', 1, 100),
                       member('healthy', 200, 200, charge=replace(NUKE, energy_cost=100)),
                       member('other-dead', 0, 100)), shields=0)
        opponent = replace(BASE, switch='sacrifice')
        old = run_battle(a, b, BASE, opponent, max_turns=300)
        snapshots = []
        new = run_battle(a, b, GUARD, opponent, max_turns=300,
                         public_observer=lambda phase, va, vb: snapshots.append((phase, va)))
        self.assertEqual(old.winner, 'b')
        self.assertEqual(new.winner, 'a')
        self.assertTrue(any('a:catch_guard_wait:' in e for e in new.events))
        self.assertEqual(new.oracle_assumptions, ())
        self.assertEqual(len(snapshots[0][1].members), 1)
        self.assertFalse(new.eligible_for_strategic_ranking)

    def test_hidden_energy_equipment_and_bench_do_not_change_initial_observation(self):
        dead = member('dead', 0, 100)
        a = SideState((member('own', 400, 400), dead, member('dead2', 0, 100)), shields=0)
        b = SideState((member('visible', 200, 200), member('unseen', 100, 100), dead), shields=0)
        changed = replace(b, members=(replace(b.current,
            combatant=replace(b.current.combatant, attack=999, defense=999, energy=100),
            charged=(replace(NUKE, move_id='SECRET'),)), member('different-unseen', 50, 100), dead))
        starts = []
        for opposing in (b, changed):
            values = []
            run_battle(a, opposing, GUARD, BASE, max_turns=1,
                       public_observer=lambda phase, va, vb: values.append(va))
            starts.append(values[0])
        self.assertEqual(starts[0], starts[1])
        self.assertNotIn('attack', {f.name for f in fields(starts[0].members[0])})

    def test_guard_can_lose_when_a_possible_catch_is_an_immediate_charge_race(self):
        dead = member('dead', 0, 100)
        a = SideState((member('own', 400, 400), dead, member('dead2', 0, 100)), shields=0)
        b = SideState((member('low', 1, 100),
                       member('healthy', 200, 200, charge=replace(NUKE, energy_cost=100), energy=11),
                       member('other-dead', 0, 100)), shields=0)
        opponent = replace(BASE, switch='sacrifice')
        old = run_battle(a, b, BASE, opponent, max_turns=300)
        new = run_battle(a, b, GUARD, opponent, max_turns=300)
        self.assertEqual(old.winner, 'a')
        self.assertEqual(new.winner, 'b')
        self.assertTrue(any('a:catch_guard_wait:' in e for e in new.events))

    def test_move_costs_survive_after_the_recent_event_window_drops_them(self):
        h = PublicHistory()
        h.observe_active('a', ('normal',), (100, 100), 3, 0)
        h.observe_fast('FAST', 1, 1)
        h.observe_charge('CHARGE', 35, 1)
        for turn in range(2, 80):
            h.observe_fast('FAST', 1, turn)
        snap = h.snapshot(79)
        self.assertEqual(snap.members[0].fast_move_gains, (('FAST', 1),))
        self.assertEqual(snap.members[0].charged_move_costs, (('CHARGE', 35),))
        self.assertFalse(any(event.kind == 'charged' and event.detail[0] == 'CHARGE'
                             for event in snap.recent_observations))
        before = h.snapshot(79)
        with self.assertRaises(ValueError):
            h.observe_fast('FAST', 2, 80)
        self.assertEqual(h.snapshot(79), before)

    def test_exporting_public_history_does_not_change_a_legacy_trajectory(self):
        a = SideState(tuple(member('a' + str(i), 100, 100) for i in range(3)), shields=0)
        b = SideState(tuple(member('b' + str(i), 100, 100) for i in range(3)), shields=0)
        old = run_battle(a, b, BASE, BASE, chance_seed=3)
        snapshots = []
        observed = run_battle(a, b, BASE, BASE, chance_seed=3,
            public_observer=lambda phase, va, vb: snapshots.append((va, vb)))
        self.assertEqual(old, observed)
        self.assertTrue(snapshots)


if __name__ == '__main__':
    unittest.main()

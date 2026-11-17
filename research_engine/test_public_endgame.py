"""Synthetic charge-window counterplay and hidden-information acceptance."""
from dataclasses import FrozenInstanceError, replace
import json
import unittest

from battle_state_core import Combatant, Move
from observable_policy import OwnMember, PolicyView, choose_banked_charge
from ordinary_team_battle import Member, SideState, _policy_view, run_battle
from public_battle_history import PublicHistory
from public_endgame import analyze_public_endgame
from public_energy import PublicMoveOptions, charge_window
from scenario_policy_battery import Policy

FAST = Move('FAST', 'normal', 1, energy_gain=1, turns=1)
NUKE = Move('NUKE', 'normal', 1000, energy_cost=90)
BASE = Policy('outcome_tree', 'cheap', 'throw_ready', 'stay', False, 'a')
ENDGAME = replace(BASE, charge='public_endgame')


def history():
    h = PublicHistory()
    h.observe_active('low', ('normal',), (1, 2), 2, 0)
    h.observe_voluntary_switch(0)
    h.observe_active('healthy', ('normal',), (60, 61), 2, 1)
    h.observe_charge('DRAIN', 90, 90)
    return h


def options(*, charge_cost=90, fast=(('FAST', 1, 1),)):
    return PublicMoveOptions('healthy', fast, (('DRAIN', 90), ('RACE', charge_cost)))


def view(h=None, source=None, **own_changes):
    own = OwnMember(('normal',), 300, 400, 90, FAST, (NUKE,))
    return PolicyView((replace(own, **own_changes),), 0, ('normal',), 0,
                      public_opponent=(h or history()).snapshot(90),
                      opponent_move_options=source or options())


def member(name, hp, maximum, *, charge=NUKE, energy=0):
    return Member(Combatant(name, ('normal',), 100, 100, maximum, hp, energy=energy), FAST, (charge,))


def battle_fixture(energy, cost, shields):
    a = SideState((member('own', 400, 400), member('dead', 0, 100),
                   member('dead2', 0, 100)), shields=shields)
    b = SideState((member('low', 1, 100),
                   member('healthy', 200, 200, charge=replace(NUKE, energy_cost=cost), energy=energy),
                   member('other-dead', 0, 100)), shields=0)
    source = {sid: PublicMoveOptions(sid, (('FAST', 1, 1),),
              (('NUKE', cost if sid == 'healthy' else 90),)) for sid in ('own', 'low', 'healthy')}
    return a, b, source


class PublicEnergyTests(unittest.TestCase):
    def test_explicit_fresh_battle_tracks_zero_energy_without_assuming_unknown_starts(self):
        fresh = PublicHistory(initial_energy_known_zero=True)
        fresh.observe_active('lead', ('normal',), (100, 100), 3, 0)
        fresh.observe_fast('FAST', 5, 1)
        fresh.observe_active('new-backline', ('normal',), (100, 100), 3, 2)
        snapshot = fresh.snapshot(2)
        self.assertEqual([m.energy_range for m in snapshot.members], [(5, 5), (0, 0)])
        self.assertIn('known_zero', snapshot.energy_basis)
        unknown = PublicHistory()
        unknown.observe_active('lead', ('normal',), (100, 100), 3, 0)
        self.assertEqual(unknown.snapshot(0).members[0].energy_range, (0, 100))
        with self.assertRaises(ValueError):
            PublicHistory(initial_energy_known_zero='true')

    def test_observed_spending_excludes_charge_but_a_longer_wait_reopens_it(self):
        h = history()
        source = options(charge_cost=20, fast=(('FAST', 5, 2),))
        now = charge_window(h.snapshot(90), source, 0)
        short = charge_window(h.snapshot(90), source, 2)
        long = charge_window(h.snapshot(90), source, 3)
        self.assertEqual(now.energy_range, (0, 10))
        self.assertFalse(now.charge_possible)
        self.assertFalse(short.charge_possible)
        self.assertTrue(long.charge_possible)
        self.assertEqual([r.move_id for r in long.charges if r.by_horizon != 'impossible'], ['RACE'])

    def test_unknown_pending_phase_permits_a_fast_to_complete_next_turn(self):
        window = charge_window(history().snapshot(90), options(charge_cost=15, fast=(('FAST', 5, 5),)), 1)
        self.assertTrue(window.charge_possible)
        self.assertEqual(window.energy_upper_by_horizon, 15)
        self.assertEqual(window.charges[1].now, 'impossible')

    def test_unseen_fast_and_unseen_charge_options_are_retained(self):
        source = options(charge_cost=20, fast=(('SLOW', 1, 5), ('FAST', 10, 1)))
        window = charge_window(history().snapshot(90), source, 1)
        self.assertTrue(window.charge_possible)
        h = history()
        h.observe_fast('SLOW', 1, 90)
        self.assertFalse(charge_window(h.snapshot(90), source, 1).charge_possible)
        # Seeing DRAIN never removes the unequipped-or-unseen RACE hypothesis.
        self.assertEqual([r.move_id for r in window.charges], ['DRAIN', 'RACE'])

    def test_affordability_does_not_claim_throw_intent(self):
        h = history()
        for _ in range(100):
            h.observe_fast('FAST', 1, 90)
        window = charge_window(h.snapshot(90), options(), 1)
        self.assertTrue(all(r.now == 'guaranteed_affordable' for r in window.charges))
        self.assertEqual(window.energy_range, (100, 100))
        self.assertNotIn('probability', window.summary())

    def test_missing_conflicting_and_wrong_species_source_stays_unknown(self):
        h = history()
        before = h.snapshot(90)
        changed = replace(options(), species_id='another-species')
        for source in (None, changed, replace(options(), charged=(('OTHER', 90),))):
            with self.subTest(source=source):
                result = charge_window(before, source, 1)
                self.assertTrue(result.charge_possible)
                self.assertIsNone(result.charges[0].move_id)
        h.observe_fast('UNRECOGNIZED', 1, 90)
        self.assertEqual(charge_window(h.snapshot(90), options(), 1).basis, 'source_observation_conflict')
        self.assertEqual(before.members[1].fast_moves_seen, ())

    def test_invalid_or_mutable_options_and_horizons_fail(self):
        with self.assertRaises(ValueError):
            PublicMoveOptions('x', [('FAST', 1, 1)], (('CHARGE', 40),))
        with self.assertRaises(ValueError):
            replace(options(), charged=(('BAD', True),))
        with self.assertRaises(ValueError):
            replace(options(), fast=(('BAD', 1, 0),))
        with self.assertRaises(FrozenInstanceError):
            options().charged = ()
        with self.assertRaises(ValueError):
            charge_window(history().snapshot(90), options(), -1)


class PublicEndgameTests(unittest.TestCase):
    def test_arbitrary_nonzero_start_cannot_claim_fresh_battle_knowledge(self):
        a, b, source = battle_fixture(11, 100, 0)
        with self.assertRaisesRegex(ValueError, 'Fresh-battle'):
            run_battle(a, b, ENDGAME, BASE, public_moves=source, fresh_battle=True)

    def test_no_charge_window_permits_only_one_catch_delay(self):
        current = view()
        delayed = analyze_public_endgame(current)
        self.assertTrue(delayed.catch_delay)
        self.assertIsNone(delayed.move)
        self.assertEqual(analyze_public_endgame(current, already_delayed=True).move, NUKE)
        self.assertEqual(json.loads(delayed.event())['window']['ready_by_horizon_costs'], [])

    def test_unseen_affordable_attack_prevents_delay(self):
        decision = analyze_public_endgame(view(source=options(charge_cost=10)))
        self.assertEqual(decision.move, NUKE)
        self.assertEqual(decision.reason, 'possible_opponent_charge')
        self.assertFalse(decision.catch_delay)

    def test_imminent_window_uses_ready_coverage_alternative(self):
        cheap = Move('CHEAP', 'normal', 1, energy_cost=20)
        own = view(source=options(charge_cost=10), energy=20, charged=(cheap, NUKE))
        self.assertIsNone(choose_banked_charge(own))
        self.assertEqual(analyze_public_endgame(own).move, cheap)
        self.assertIsNone(analyze_public_endgame(replace(own, opponent_move_options=options())).move)
        self.assertIsNone(analyze_public_endgame(replace(own, own=(replace(own.own[0], energy=0),))).move)

    def test_cooldown_hp_cap_and_fainted_catcher_controls_remain(self):
        current = view()
        for modified in (view(hp=100), view(energy=99),
                         replace(current, public_opponent=None),
                         replace(current, public_opponent=replace(current.public_opponent,
                                                        switch_remaining_range=(0, 1)))):
            self.assertEqual(analyze_public_endgame(modified).move, NUKE)
        public = current.public_opponent
        low = replace(public.members[0], hp_percent_range=(0, 0), fainted=True)
        self.assertEqual(analyze_public_endgame(replace(current, public_opponent=replace(
            public, members=(low, public.members[1]), remaining_count=1))).move, NUKE)

    def test_hidden_true_stats_energy_equipment_bench_and_pending_do_not_change_decision(self):
        a, b, source = battle_fixture(11, 100, 0)
        b = replace(b, active=1)
        source['healthy'] = replace(options(), charged=(('DRAIN', 90), ('NUKE', 100), ('SECRET', 90)))
        public = history().snapshot(90)
        original = _policy_view(a, b, public_opponent=public, public_moves=source)
        altered = replace(b, members=(b.members[0], replace(b.members[1],
                          combatant=replace(b.members[1].combatant, attack=999, defense=999, energy=100),
                          fast=replace(FAST, energy_gain=100), charged=(replace(NUKE, move_id='SECRET'),)),
                          member('unknown-bench', 100, 100)), pending_fast=20)
        changed = _policy_view(a, altered, public_opponent=public, public_moves=source)
        self.assertEqual(original, changed)
        self.assertEqual(analyze_public_endgame(original).window.basis, 'source_declared_options_and_public_energy')
        self.assertEqual(analyze_public_endgame(original), analyze_public_endgame(changed))

    def test_revealed_expensive_spend_allows_catch_avoidance_in_full_battle(self):
        a, b, source = battle_fixture(20, 90, 1)
        baseline = replace(BASE, shield='outcome_tree')
        opponent = replace(BASE, switch='sacrifice')
        # Measured animation time now also lets the baseline win this fixture.
        measured_old = run_battle(a, b, baseline, opponent, max_turns=300)
        measured_new = run_battle(a, b, replace(baseline, charge='public_endgame'), opponent,
                                  max_turns=300, public_moves=source)
        self.assertEqual((measured_old.winner, measured_new.winner), ('a', 'a'))
        self.assertTrue(measured_new.timing['depends_on_measured_durations'])
        self.assertEqual(measured_new.timing['duration_evidence_label'], 'MEASURED')
        # Preserve the original policy comparison under its explicit historical
        # zero-extra hypothesis; it is no longer the default or a measurement.
        from elapsed_clock import ElapsedClockModel
        historical = ElapsedClockModel(0)
        old = run_battle(a, b, baseline, opponent, max_turns=300, elapsed_clock_model=historical)
        new = run_battle(a, b, replace(baseline, charge='public_endgame'), opponent,
                         max_turns=300, public_moves=source, elapsed_clock_model=historical)
        self.assertEqual((old.winner, new.winner), ('b', 'a'))
        self.assertTrue(any('catch_delay_without_charge_window' in event for event in new.events))
        self.assertTrue(any('b:charge:NUKE' in event and 'shield=1' in event for event in new.events))
        self.assertEqual(new.oracle_assumptions, ())

    def test_possible_charge_race_throws_and_repairs_the_old_guard_loss(self):
        a, b, source = battle_fixture(11, 100, 0)
        opponent = replace(BASE, switch='sacrifice')
        old = run_battle(a, b, replace(BASE, charge='catch_guard'), opponent, max_turns=300)
        new = run_battle(a, b, ENDGAME, opponent, max_turns=300, public_moves=source)
        self.assertEqual((old.winner, new.winner), ('b', 'a'))
        self.assertTrue(any('possible_opponent_charge' in event for event in new.events))
        self.assertFalse(any('catch_delay_without_charge_window' in event for event in new.events))
        self.assertEqual(new.oracle_assumptions, ())
        self.assertFalse(new.eligible_for_strategic_ranking)

    def test_conservative_unknown_energy_can_still_miss_a_winning_catch_delay(self):
        a, b, source = battle_fixture(0, 100, 0)
        opponent = replace(BASE, switch='sacrifice')
        old = run_battle(a, b, replace(BASE, charge='catch_guard'), opponent, max_turns=300)
        new = run_battle(a, b, ENDGAME, opponent, max_turns=300, public_moves=source)
        self.assertEqual((old.winner, new.winner), ('a', 'b'))
        self.assertTrue(any('possible_opponent_charge' in event for event in new.events))

    def test_caller_source_mutation_cannot_change_an_inflight_decision(self):
        a, b, source = battle_fixture(20, 90, 1)
        policy = replace(ENDGAME, shield='outcome_tree')
        opponent = replace(BASE, switch='sacrifice')
        expected = run_battle(a, b, policy, opponent, max_turns=300, public_moves=source)
        observed = run_battle(a, b, policy, opponent, max_turns=300, public_moves=source,
                              public_observer=lambda *_: source.clear())
        self.assertEqual(expected, observed)


if __name__ == '__main__':
    unittest.main()

"""Synthetic checks for the opt-in public-rollout switch policy."""
from dataclasses import replace
from itertools import product
import unittest
from unittest.mock import patch

from battle_state_core import Combatant, Move
from elapsed_clock import ElapsedClockModel
from public_battle_history import PublicHistory
import ordinary_team_battle as otb
from ordinary_team_battle import (Member, PublicRolloutInputs, SideState, PUBLIC_ROLLOUT_DECIDING_LEVELS, PUBLIC_ROLLOUT_OPPONENTS,
                                  PUBLIC_ROLLOUT_SEED, PUBLIC_ROLLOUT_TURNS, public_opponent_side,
                                  public_rollout_switch, run_battle)
from scenario_policy_battery import Policy

BASE = Policy('protect', 'cheap', 'throw_ready', 'stay', False, 'a')
SWITCHER = replace(BASE, switch='public_rollout')


def fast(kind, power=6):
    return Move('F_' + kind, kind, power, energy_gain=4, turns=1)


def member(name, kinds, attack_type, hp=120, energy=0, power=6):
    return Member(Combatant(name, kinds, 100, 100, 120, hp, energy),
                  fast(attack_type, power), (Move('C_' + attack_type, attack_type, 40, energy_cost=40),))


def own_team(hp=120):
    return SideState((member('grass', ('grass',), 'grass', hp), member('water', ('water',), 'water'),
                      member('fire', ('fire',), 'fire')), shields=1)


def foe_team(lead='fire', bench=('dragon', 'ice')):
    return SideState(tuple(member(k, (k,), k) for k in (lead, *bench)), shields=1)


def source_member(seen):
    return member(seen.species_id, seen.types, seen.types[0])


SOURCE = PublicRolloutInputs(source_member)


def capture(a, b, turns=4):
    seen = []

    def spy(side, view, policy, forecast, *, after_charge=False):
        seen.append((side, view, after_charge))
        return None

    with patch('ordinary_team_battle.public_rollout_switch', side_effect=spy):
        run_battle(a, b, SWITCHER, BASE, max_turns=turns, public_rollout_member=source_member)
    return seen


def enumerate_options(side, view, policy, after_charge):
    """Independent enumeration of the same legal opening actions."""
    opponent = public_opponent_side(view.public_opponent, view.opponent_shields, SOURCE)
    rollout = replace(policy, switch='stay')
    scores = {}
    for option in (None, *[i for i in side.remaining if i != side.active]):
        start = side.swap(option) if after_charge and option is not None else side
        worst = None
        for model in PUBLIC_ROLLOUT_OPPONENTS:
            record = run_battle(start, opponent, rollout, model,
                                max_turns=PUBLIC_ROLLOUT_TURNS, chance_seed=PUBLIC_ROLLOUT_SEED,
                                _opening_switch=None if after_charge else option, _start_after_charge=after_charge)
            levels = record.objective('a', opponent_starting_shields=opponent.shields).levels()
            worst = levels if worst is None else min(worst, levels)
        scores[option] = worst[:PUBLIC_ROLLOUT_DECIDING_LEVELS]
    best = max(scores.values())
    return scores, [o for o, s in scores.items() if s == best]


class PublicRolloutSwitchTests(unittest.TestCase):
    def test_unrevealed_reserves_do_not_reach_the_model(self):
        a, b = own_team(), foe_team()
        other = replace(b, members=(b.members[0], member('secret', ('steel',), 'steel'),
                                    member('secret2', ('ghost',), 'ghost')))
        for (_, v1, _), (_, v2, _) in zip(capture(a, b), capture(a, other)):
            m1 = public_opponent_side(v1.public_opponent, v1.opponent_shields, SOURCE)
            m2 = public_opponent_side(v2.public_opponent, v2.opponent_shields, SOURCE)
            self.assertEqual(m1, m2)
            alive = [m for m in m1.members if m.combatant.hp > 0]
            self.assertEqual([m.combatant.species_id for m in alive], ['fire', 'unseen_reserve_0', 'unseen_reserve_1'])
            for stand_in in alive[1:]:
                self.assertEqual((stand_in.fast, stand_in.charged), (alive[0].fast, alive[0].charged))
                self.assertEqual((stand_in.combatant.hp, stand_in.combatant.energy), (120, 0))
            self.assertEqual(len({m.combatant.species_id for m in m1.members}), 3)

    def test_public_hp_and_energy_come_from_the_visible_estimate(self):
        a, b = own_team(), foe_team()
        side, view, _ = capture(a, b)[-1]
        public = view.public_opponent
        model = public_opponent_side(public, view.opponent_shields, SOURCE)
        seen = next(m for m in public.members if m.species_id == 'fire')
        low, high = seen.hp_percent_range
        self.assertEqual(model.members[0].combatant.energy, seen.energy_range[1])
        self.assertEqual(model.members[0].combatant.hp, max(1, round(120 * (low + high) / 200)))
        self.assertEqual(model.shields, view.opponent_shields)
        self.assertEqual(model.pending_fast, 0)
        staged = replace(public, members=tuple(replace(m, attack_stage_range=(1, 1), defense_stage_range=(-2, 0))
                                               for m in public.members))
        self.assertEqual((public_opponent_side(staged, view.opponent_shields, SOURCE).members[0].combatant.attack_stage,
                          public_opponent_side(staged, view.opponent_shields, SOURCE).members[0].combatant.defense_stage), (1, -1))
        unknown = replace(public, members=tuple(replace(m, attack_stage_range=(-4, 4)) for m in public.members))
        self.assertEqual(public_opponent_side(unknown, view.opponent_shields, SOURCE).members[0].combatant.attack_stage, 0)
        fainted = replace(public, remaining_count=1)
        self.assertEqual(sum(m.combatant.hp > 0 for m in public_opponent_side(fainted, view.opponent_shields, SOURCE).members), 1)

    def test_switch_timer_and_pending_fast_block_the_choice(self):
        side, view, _ = capture(own_team(), foe_team())[-1]
        for busy in (replace(side, switch_clock=1), replace(side, pending_fast=1)):
            self.assertIsNone(public_rollout_switch(busy, view, SWITCHER, SOURCE))

    def test_choice_matches_brute_force_over_all_options_and_ties_stay(self):
        checked = switched = 0
        for lead, hp, foe_energy in product(('fire', 'water', 'grass', 'normal'), (30, 70, 120), (0, 20, 40)):
            a = own_team(hp)
            b = foe_team(lead)
            b = replace(b, members=(replace(b.members[0], combatant=replace(b.members[0].combatant, energy=foe_energy)),
                                    *b.members[1:]))
            for side, view, after_charge in capture(a, b, turns=3):
                if not side.switch_ready or side.pending_fast:
                    continue
                choice = public_rollout_switch(side, view, SWITCHER, SOURCE, after_charge=after_charge)
                scores, best = enumerate_options(side, view, SWITCHER, after_charge)
                self.assertIn(choice, best)
                if None in best:
                    self.assertIsNone(choice)
                self.assertEqual(choice, best[0])
                checked += 1
                switched += choice is not None
        self.assertGreater(checked, 50)
        self.assertGreater(switched, 0)

    def test_post_charge_switch_uses_the_same_choice(self):
        a, b = own_team(), foe_team()
        for side, view, after_charge in capture(a, b, turns=3):
            if not side.switch_ready or side.pending_fast:
                continue
            expected = public_rollout_switch(side, view, SWITCHER, SOURCE, after_charge=True)
            moved, target = otb._post_charged_switch(side, SWITCHER, view, forecast=SOURCE)
            self.assertEqual(target, expected)
            self.assertEqual(moved, side if expected is None else side.swap(expected))
        with self.assertRaises(ValueError):
            otb._post_charged_switch(a, SWITCHER, None, forecast=SOURCE)

    def test_replacement_matches_brute_force_and_ignores_hidden_reserves(self):
        replacer = replace(BASE, replacement='public_rollout')
        seen = []
        real = otb.public_rollout_replacement
        def spy(side, view, policy, forecast, *, after_charge):
            choice = real(side, view, policy, forecast, after_charge=after_charge)
            seen.append((side, view, policy, choice, after_charge))
            return choice
        cases = 0
        for lead, hp in product(('fire', 'water', 'grass', 'normal'), (30, 120)):
            a, b = own_team(hp), foe_team(lead)
            with patch('ordinary_team_battle.public_rollout_replacement', side_effect=spy):
                run_battle(a, b, replacer, BASE, max_turns=600, public_rollout_member=source_member)
        for side, view, policy, choice, after_charge in seen:
            public = view.public_opponent
            options = [i for i in side.remaining if i != side.active]
            opponent = public_opponent_side(public, view.opponent_shields, SOURCE)
            if len(options) == 1:
                self.assertEqual(choice, options[0])
                continue
            self.assertIsNotNone(opponent)
            rollout = otb._rollout_policy(policy)
            scores = {}
            for o in options:
                total = [0.0, 0.0]
                for w, model in otb.public_opponent_completions(public, view.opponent_shields, SOURCE):
                    rec = run_battle(side.swap(o, forced=True), model, rollout, otb.PUBLIC_ROLLOUT_OPPONENT,
                                     max_turns=PUBLIC_ROLLOUT_TURNS, chance_seed=PUBLIC_ROLLOUT_SEED,
                                     _start_after_charge=after_charge)
                    u = 1.0 if rec.winner == 'a' else 0.0 if rec.winner == 'b' else 0.5 if rec.reason == 'faint' else 0.0
                    total[0] += w * u
                    total[1] += w * (sum(m.combatant.hp for m in rec.a.members) - sum(m.combatant.hp for m in rec.b.members))
                scores[o] = (round(total[0], 12), round(total[1], 9))
            best = max(scores.values())
            self.assertEqual(choice, next(o for o in options if scores[o] == best))
            cases += 1
        self.assertGreater(cases, 0)
        self.assertEqual(otb._rollout_policy(replacer).replacement, 'typed_pressure')

    def test_usage_prior_completions_are_weighted_and_never_see_hidden_members(self):
        calls = []
        def prior(seen, unseen):
            calls.append((seen, unseen))
            return [(3.0, tuple(member('p%d_%d' % (j, i), ('dragon',), 'dragon') for i in range(unseen))) for j in range(4)]
        a, b = own_team(), foe_team()
        side, view, _ = capture(a, b)[-1]
        public = view.public_opponent
        with_prior = replace(SOURCE, reserve_prior=prior)
        models = otb.public_opponent_completions(public, view.opponent_shields, with_prior)
        self.assertEqual(len(models), 4)
        self.assertAlmostEqual(sum(w for w, _ in models), 1.0)
        self.assertEqual(calls, [(('fire',), 2)])
        self.assertEqual([m.combatant.species_id for m in models[0][1].members], ['fire', 'p0_0', 'p0_1'])
        self.assertEqual(otb.public_opponent_completions(public, view.opponent_shields, SOURCE),
                         [(1.0, public_opponent_side(public, view.opponent_shields, SOURCE))])

    def test_double_knockout_uses_last_seen_template(self):
        a, b = own_team(), foe_team()
        side, view, _ = capture(a, b)[-1]
        public = view.public_opponent
        gone = replace(public, members=tuple(replace(m, hp_percent_range=(0, 0), fainted=True) for m in public.members),
                       remaining_count=2)
        model = public_opponent_side(gone, view.opponent_shields, SOURCE)
        self.assertEqual([m.combatant.species_id for m in model.members if m.combatant.hp > 0],
                         ['unseen_reserve_0', 'unseen_reserve_1'])
        self.assertIsNone(public_opponent_side(replace(gone, remaining_count=0), view.opponent_shields, SOURCE))

    def test_full_battles_are_not_oracle(self):
        record = run_battle(own_team(), foe_team('fire'), SWITCHER, BASE, max_turns=600, public_rollout_member=source_member)
        self.assertFalse(record.oracle_assumptions)

    def test_hidden_moves_and_stats_do_not_change_a_first_forced_replacement(self):
        own = own_team(0)
        foe = foe_team()
        original = foe.current
        changed = replace(original, charged=(Move('HIDDEN', 'electric', 150, energy_cost=35),),
                          combatant=replace(original.combatant, attack=187, defense=86, hp=153, max_hp=153))
        alt = replace(foe, members=(changed, *foe.members[1:]))
        policy = replace(BASE, replacement='public_rollout')
        first = [run_battle(own, opposite, policy, BASE, chance_seed=0, fresh_battle=True,
                            public_rollout_member=source_member).events[0] for opposite in (foe, alt)]
        self.assertTrue(first[0].startswith('a:forced_swap:'))
        self.assertEqual(first[0], first[1])

    def test_forecast_uses_observed_turn_and_elapsed_switch_lockouts(self):
        history = PublicHistory()
        history.observe_active('fire', ('fire',), (100, 100), 3, 0)
        history.observe_voluntary_switch(0, elapsed_ms=0)
        proxy = public_opponent_side(history.snapshot(1), 1, SOURCE)
        self.assertEqual(proxy.switch_clock, 89)
        self.assertFalse(proxy.switch_ready)
        clock = ElapsedClockModel(9501)
        actual = history.snapshot(1, elapsed_ms=10001)
        projected = public_opponent_side(actual, 1, replace(SOURCE, elapsed_clock_model=clock))
        self.assertEqual(projected.switch_remaining_ms, 34999)
        self.assertFalse(projected.switch_ready)
        for policy, own in ((SWITCHER, own_team()), (replace(BASE, replacement='public_rollout'), own_team(0))):
            with self.subTest(policy=policy):
                record = run_battle(own, foe_team(), policy, BASE, max_turns=5, chance_seed=0,
                                    public_rollout_member=source_member, elapsed_clock_model=clock)
                self.assertGreater(record.elapsed_real_ms, 0)

    def test_actual_quick_swap_loses_when_the_preswapped_forecast_wins(self):
        own = SideState((member('lead', ('grass',), 'grass', 2, power=1),
                         member('pivot', ('water',), 'water', 5, power=40),
                         member('dead', ('ghost',), 'ghost', 0)), shields=0)
        lead = member('fire', ('fire',), 'fire', 20, power=18)
        lead = replace(lead, combatant=replace(lead.combatant, max_hp=20))
        foe = SideState((lead, member('dead1', ('dark',), 'dark', 0),
                         member('dead2', ('ice',), 'ice', 0)), shields=0)
        source = lambda seen: lead if seen.species_id == 'fire' else None
        ready = run_battle(own.swap(1), foe, BASE, BASE)
        quick = run_battle(own, foe, replace(BASE, switch='swap_first'), BASE)
        corrected = run_battle(own, foe, SWITCHER, BASE, public_rollout_member=source, fresh_battle=True)
        self.assertEqual((ready.winner, quick.winner), ('a', 'b'))
        self.assertNotIn('a:swap:1', corrected.events)

    def test_policy_is_opt_in(self):
        self.assertEqual(Policy('protect', 'cheap', 'throw_ready', 'stay', False, 'a').switch, 'stay')


if __name__ == '__main__':
    unittest.main()

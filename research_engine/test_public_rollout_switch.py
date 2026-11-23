"""Synthetic checks for the opt-in public-rollout switch policy."""
from dataclasses import replace
from itertools import product
import unittest
from unittest.mock import patch

from battle_state_core import Combatant, Move
import ordinary_team_battle as otb
from ordinary_team_battle import (Member, SideState, PUBLIC_ROLLOUT_DECIDING_LEVELS, PUBLIC_ROLLOUT_OPPONENTS,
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


def capture(a, b, turns=4):
    seen = []
    def spy(side, other, public, policy):
        seen.append((side, other, public))
        return None
    with patch('ordinary_team_battle.public_rollout_switch', side_effect=spy):
        run_battle(a, b, SWITCHER, BASE, max_turns=turns)
    return seen


def enumerate_options(side, other, public, policy):
    """Independent brute force over every legal stay/switch option."""
    opponent = public_opponent_side(other, public)
    rollout = replace(policy, switch='stay')
    scores = {}
    for option in (None, *[i for i in side.remaining if i != side.active]):
        start = side if option is None else side.swap(option)
        worst = None
        for model in PUBLIC_ROLLOUT_OPPONENTS:
            record = run_battle(start, opponent, rollout, model,
                                max_turns=PUBLIC_ROLLOUT_TURNS, chance_seed=PUBLIC_ROLLOUT_SEED)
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
        for (_, o1, p1), (_, o2, p2) in zip(capture(a, b), capture(a, other)):
            m1, m2 = public_opponent_side(o1, p1), public_opponent_side(o2, p2)
            self.assertEqual(m1, m2)
            alive = [m for m in m1.members if m.combatant.hp > 0]
            self.assertEqual([m.combatant.species_id for m in alive], ['fire', 'unseen_reserve_0', 'unseen_reserve_1'])
            for stand_in in alive[1:]:
                self.assertEqual((stand_in.fast, stand_in.charged), (alive[0].fast, alive[0].charged))
                self.assertEqual((stand_in.combatant.hp, stand_in.combatant.energy), (120, 0))
            self.assertEqual(len({m.combatant.species_id for m in m1.members}), 3)

    def test_public_hp_and_energy_come_from_the_visible_estimate(self):
        a, b = own_team(), foe_team()
        side, other, public = capture(a, b)[-1]
        model = public_opponent_side(other, public)
        seen = next(m for m in public.members if m.species_id == 'fire')
        low, high = seen.hp_percent_range
        self.assertEqual(model.members[0].combatant.energy, seen.energy_range[1])
        self.assertEqual(model.members[0].combatant.hp, max(1, round(120 * (low + high) / 200)))
        self.assertEqual(model.shields, other.shields)
        self.assertEqual(model.pending_fast, other.pending_fast)
        staged = replace(public, members=tuple(replace(m, attack_stage_range=(1, 1), defense_stage_range=(-2, 0))
                                               for m in public.members))
        self.assertEqual((public_opponent_side(other, staged).members[0].combatant.attack_stage,
                          public_opponent_side(other, staged).members[0].combatant.defense_stage), (1, -1))
        unknown = replace(public, members=tuple(replace(m, attack_stage_range=(-4, 4)) for m in public.members))
        self.assertEqual(public_opponent_side(other, unknown).members[0].combatant.attack_stage, 0)
        busy = public_opponent_side(replace(other, pending_fast=1), public)
        self.assertEqual(busy.pending_fast, 1)
        fainted = replace(public, remaining_count=1)
        self.assertEqual(sum(m.combatant.hp > 0 for m in public_opponent_side(other, fainted).members), 1)

    def test_switch_timer_and_pending_fast_block_the_choice(self):
        a, b = own_team(), foe_team()
        side, other, public = capture(a, b)[-1]
        self.assertIsNone(public_rollout_switch(replace(side, switch_clock=1), other, public, SWITCHER))
        self.assertIsNone(otb._voluntary_target(replace(side, switch_clock=1), other, SWITCHER, BASE, 3,
                                                otb._policy_view(side, other, public_opponent=public)))

    def test_choice_matches_brute_force_over_all_options_and_ties_stay(self):
        checked = switched = 0
        for lead, hp, foe_energy in product(('fire', 'water', 'grass', 'normal'), (30, 70, 120), (0, 20, 40)):
            a = own_team(hp)
            b = foe_team(lead)
            b = replace(b, members=(replace(b.members[0], combatant=replace(b.members[0].combatant, energy=foe_energy)),
                                    *b.members[1:]))
            for side, other, public in capture(a, b, turns=3):
                if not side.switch_ready or side.pending_fast:
                    continue
                choice = public_rollout_switch(side, other, public, SWITCHER)
                scores, best = enumerate_options(side, other, public, SWITCHER)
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
        for side, other, public in capture(a, b, turns=3):
            if not side.switch_ready or side.pending_fast:
                continue
            view = otb._policy_view(side, other, public_opponent=public)
            expected = public_rollout_switch(side, other, public, SWITCHER)
            moved, target = otb._post_charged_switch(side, SWITCHER, view, other)
            self.assertEqual(target, expected)
            self.assertEqual(moved, side if expected is None else side.swap(expected))
        with self.assertRaises(ValueError):
            otb._post_charged_switch(a, SWITCHER, None, b)

    def test_replacement_matches_brute_force_and_ignores_hidden_reserves(self):
        replacer = replace(BASE, replacement='public_rollout')
        seen = []
        real = otb.public_rollout_replacement
        def spy(side, other, public, policy):
            choice = real(side, other, public, policy)
            seen.append((side, other, public, policy, choice))
            return choice
        cases = 0
        for lead, hp in product(('fire', 'water', 'grass', 'normal'), (30, 120)):
            a, b = own_team(hp), foe_team(lead)
            with patch('ordinary_team_battle.public_rollout_replacement', side_effect=spy):
                run_battle(a, b, replacer, BASE, max_turns=600)
        for side, other, public, policy, choice in seen:
            options = [i for i in side.remaining if i != side.active]
            opponent = public_opponent_side(other, public)
            if opponent is None or len(options) == 1:
                self.assertEqual(choice, options[0]); continue
            rollout = otb._rollout_policy(policy)
            scores = {}
            for o in options:
                total = [0.0, 0.0]
                for w, model in otb.public_opponent_completions(other, public):
                    rec = run_battle(side.swap(o, forced=True), model, rollout, otb.PUBLIC_ROLLOUT_OPPONENT,
                                     max_turns=PUBLIC_ROLLOUT_TURNS, chance_seed=PUBLIC_ROLLOUT_SEED)
                    u = 1.0 if rec.winner == 'a' else 0.0 if rec.winner == 'b' else 0.5 if rec.reason == 'faint' else 0.0
                    total[0] += w * u
                    total[1] += w * (sum(m.combatant.hp for m in rec.a.members) - sum(m.combatant.hp for m in rec.b.members))
                scores[o] = (round(total[0], 12), round(total[1], 9))
            best = max(scores.values())
            self.assertEqual(choice, next(o for o in options if scores[o] == best))
            hidden = replace(other, members=tuple(
                m if any(p.species_id == m.combatant.species_id for p in public.members)
                else member('secret%d' % i, ('steel',), 'steel') for i, m in enumerate(other.members)))
            self.assertEqual(public_opponent_side(hidden, public), opponent)
            cases += 1
        self.assertGreater(cases, 0)
        self.assertEqual(otb._rollout_policy(replacer).replacement, 'typed_pressure')

    def test_usage_prior_completions_are_weighted_and_never_see_hidden_members(self):
        calls = []
        def prior(seen, unseen):
            calls.append((seen, unseen))
            return [(3.0, tuple(member('p%d_%d' % (j, i), ('dragon',), 'dragon') for i in range(unseen))) for j in range(4)]
        a, b = own_team(), foe_team()
        side, other, public = capture(a, b)[-1]
        hidden = replace(other, members=(other.members[0], member('secret', ('steel',), 'steel'),
                                         member('secret2', ('ghost',), 'ghost')))
        old = otb.PUBLIC_RESERVE_PRIOR
        try:
            otb.PUBLIC_RESERVE_PRIOR = prior
            m1 = otb.public_opponent_completions(other, public)
            m2 = otb.public_opponent_completions(hidden, public)
        finally:
            otb.PUBLIC_RESERVE_PRIOR = old
        self.assertEqual(m1, m2)
        self.assertEqual(len(m1), otb.PUBLIC_RESERVE_TOP_K)
        self.assertAlmostEqual(sum(w for w, _ in m1), 1.0)
        self.assertEqual(calls[0], (('fire',), 2))
        self.assertEqual([m.combatant.species_id for m in m1[0][1].members], ['fire', 'p0_0', 'p0_1'])
        self.assertEqual(otb.public_opponent_completions(other, public), [(1.0, public_opponent_side(other, public))])

    def test_double_knockout_uses_last_seen_template(self):
        a, b = own_team(), foe_team()
        side, other, public = capture(a, b)[-1]
        gone = replace(public, members=tuple(replace(m, hp_percent_range=(0, 0), fainted=True) for m in public.members),
                       remaining_count=2)
        model = public_opponent_side(other, gone)
        self.assertEqual([m.combatant.species_id for m in model.members if m.combatant.hp > 0],
                         ['unseen_reserve_0', 'unseen_reserve_1'])
        self.assertIsNone(public_opponent_side(other, replace(gone, remaining_count=0)))

    def test_full_battles_are_not_oracle(self):
        record = run_battle(own_team(), foe_team('fire'), SWITCHER, BASE, max_turns=600)
        self.assertFalse(record.oracle_assumptions)

    def test_policy_is_opt_in(self):
        self.assertEqual(Policy('protect', 'cheap', 'throw_ready', 'stay', False, 'a').switch, 'stay')


if __name__ == '__main__':
    unittest.main()

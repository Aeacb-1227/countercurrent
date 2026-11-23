"""Synthetic checks for the opt-in public-rollout switch policy."""
from dataclasses import replace
from itertools import product
import unittest
from unittest.mock import patch

from battle_state_core import Combatant, Move
import ordinary_team_battle as otb
from ordinary_team_battle import (Member, SideState, PUBLIC_ROLLOUT_OPPONENT, PUBLIC_ROLLOUT_SEED,
                                  PUBLIC_ROLLOUT_TURNS, public_opponent_side, public_rollout_switch,
                                  run_battle)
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
        record = run_battle(start, opponent, rollout, PUBLIC_ROLLOUT_OPPONENT,
                            max_turns=PUBLIC_ROLLOUT_TURNS, chance_seed=PUBLIC_ROLLOUT_SEED)
        scores[option] = record.objective('a', opponent_starting_shields=opponent.shields).levels()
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
            self.assertEqual([m.combatant.species_id for m in m1.members if m.combatant.hp > 0], ['fire'])

    def test_public_hp_and_energy_come_from_the_visible_estimate(self):
        a, b = own_team(), foe_team()
        side, other, public = capture(a, b)[-1]
        model = public_opponent_side(other, public)
        seen = next(m for m in public.members if m.species_id == 'fire')
        low, high = seen.hp_percent_range
        self.assertEqual(model.members[0].combatant.energy, seen.energy_range[1])
        self.assertEqual(model.members[0].combatant.hp, max(1, round(120 * (low + high) / 200)))
        self.assertEqual(model.shields, other.shields)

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

    def test_policy_switches_out_of_a_losing_type_matchup(self):
        record = run_battle(own_team(), foe_team('fire'), SWITCHER, BASE, max_turns=600)
        self.assertTrue(any(e.startswith('a:swap:1') for e in record.events))
        self.assertFalse(record.oracle_assumptions)

    def test_policy_is_opt_in(self):
        self.assertEqual(Policy('protect', 'cheap', 'throw_ready', 'stay', False, 'a').switch, 'stay')


if __name__ == '__main__':
    unittest.main()

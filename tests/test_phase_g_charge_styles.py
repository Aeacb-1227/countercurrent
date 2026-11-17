import unittest

from countercurrent.experiments import (
    DEFAULT_OPPONENT_POLICIES, POLICIES, opponent_weights, shield_errors,
)
from research_engine.ordinary_team_battle import run_battle
from research_engine.shield_tree import ShieldTreeConfig
from research_engine.test_shield_tree import side, STAY, NUKE


class ChargeStyleTests(unittest.TestCase):
    def test_lookahead_and_style_baselines_diverge(self):
        a = side('a', (55, 0, 0), energy=0, shields=0, moves=(NUKE,))
        b = side('b', (80, 0, 0), energy=60, shields=0)
        first = {}
        for style in DEFAULT_OPPONENT_POLICIES:
            record = run_battle(a, b, STAY, POLICIES[style], chance_seed=0,
                                max_turns=20, shield_tree_config=ShieldTreeConfig(max_depth=0))
            first[style] = next(e.split(':')[2] for e in record.events if e.startswith('b:charge:'))
        self.assertEqual(first, {'experienced': 'NUKE', 'bait_heavy': 'CHIP', 'nuke_heavy': 'NUKE'})

        # Only the cheap button is initially reachable, but a fast finish saves energy.
        a = side('a', (3, 0, 0), energy=0, shields=0)
        b = side('b', (80, 0, 0), energy=30, shields=0)
        from dataclasses import replace
        a = a.replace_member(replace(a.current, fast=replace(a.current.fast, turns=3)))
        experienced = run_battle(a, b, STAY, POLICIES['experienced'], max_turns=8)
        bait = run_battle(a, b, STAY, POLICIES['bait_heavy'], max_turns=8)
        nuke = run_battle(a, b, STAY, POLICIES['nuke_heavy'], max_turns=8)
        self.assertIn('b:charge_lookahead:hold:turn=0', experienced.events)
        self.assertTrue(any(e.startswith('b:charge:CHIP:') for e in bait.events))
        self.assertFalse(any(e.startswith('b:charge:') for e in nuke.events))
        self.assertAlmostEqual(sum(opponent_weights(DEFAULT_OPPONENT_POLICIES).values()), 1)
        self.assertEqual(shield_errors(), {'own': .05, 'experienced': .05,
                                          'bait_heavy': .15, 'nuke_heavy': .10})

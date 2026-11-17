"""Native charge decisions and equipment comparisons on deterministic fixtures."""
from dataclasses import replace
import unittest

try:
    from .ordinary_team_battle import run_battle
    from .shield_tree import ShieldTreeConfig
    from .test_shield_tree import side, STAY, CHIP, NUKE, fixture
except ImportError:
    from ordinary_team_battle import run_battle
    from shield_tree import ShieldTreeConfig
    from test_shield_tree import side, STAY, CHIP, NUKE, fixture


class ChargeLookaheadTests(unittest.TestCase):
    def battle(self, a, b, mode='charge_lookahead', **kwargs):
        return run_battle(a, b, replace(STAY, charge=mode), STAY,
                          shield_tree_config=ShieldTreeConfig(max_depth=0),
                          max_turns=40, chance_seed=0, **kwargs)

    def first_decision(self, record):
        return next(e.split(':')[2] for e in record.events if e.startswith('a:charge_lookahead:'))

    def test_cheap_nuke_and_hold_each_win_a_distinct_position(self):
        quick = replace(CHIP, power=40)
        a = side('a', (100, 0, 0), energy=60, shields=0, moves=(quick, NUKE))
        for name, actor, hp in (
                ('CHIP', a, (15, 15, 0)),
                ('NUKE', a, (55, 0, 0)),
                ('hold', a, (3, 0, 0))):
            with self.subTest(name=name):
                b = side('b', hp, energy=0, shields=0)
                if name == "hold":
                    b = b.replace_member(replace(b.current, fast=replace(b.current.fast, turns=3)))
                self.assertEqual(self.first_decision(self.battle(actor, b)), name)

    def test_weak_extra_move_can_be_ignored(self):
        a = side('a', (9, 0, 0), shields=0)
        b = side('b', (55, 0, 0), energy=60, shields=0, moves=(NUKE,))
        only = a.replace_member(replace(a.current, charged=(NUKE,)))
        self.assertEqual(self.battle(only, b, 'cheap').winner, 'a')
        self.assertEqual(self.battle(a, b, 'cheap').winner, 'b')
        self.assertEqual(self.battle(only, b).winner, 'a')
        self.assertEqual(self.battle(a, b).winner, 'a')

    def test_allowlist_limits_intended_options(self):
        a = side('a', (9, 0, 0), shields=0)
        b = side('b', (55, 0, 0), energy=60, shields=0, moves=(NUKE,))
        record = self.battle(a, b, charge_allowlists_a=(('CHIP',),) * 3)
        self.assertFalse(any(e.startswith('a:charge:NUKE') for e in record.events))
        self.assertTrue(any(e.startswith('a:charge_lookahead:') for e in record.events))

    def test_actual_shield_tree_replays_lookahead_intent(self):
        a, b = fixture('shield')
        actor = replace(STAY, charge='charge_lookahead')
        record = run_battle(a, b, actor, actor, chance_seed=0,
                            shield_tree_config=ShieldTreeConfig(max_depth=1))
        self.assertGreater(record.shield_tree['actual']['charge_branches'], 0)
        self.assertGreater(record.shield_tree['actual']['tree'], 0)
        self.assertEqual(record, run_battle(a, b, actor, actor, chance_seed=0,
                                            shield_tree_config=ShieldTreeConfig(max_depth=1)))

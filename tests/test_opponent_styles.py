"""Weighted style aggregation, seeded imperfect shielding, and diagnostics."""
import copy
import unittest
from dataclasses import replace
from unittest.mock import patch
from countercurrent.catalog import Catalog
from countercurrent.experiments import experiment_request, POLICIES
from countercurrent.engine_contract import capabilities
from countercurrent.run_search import summarize
from research_engine.shield_tree import ShieldTreeConfig
from research_engine.ordinary_team_battle import run_battle, _charged_choice
from research_engine.test_shield_tree import side, CHIP, NUKE, STAY
from tests.test_experiments import request


def cell(catalog, own, opponent, pa, pb, *args, **kwargs):
    win = pb == 'experienced'
    return dict(status='resolved', reason='faint', winner='a' if win else 'b', utility=int(win),
                turns=1, events=[], remaining_hp={'a': [1,0,0] if win else [0,0,0],
                                                'b': [0,0,0] if win else [1,0,0]},
                eligible_for_strategic_ranking=False)


class OpponentStyleTests(unittest.TestCase):
    def test_weights_normalize_and_change_headline_and_report_styles(self):
        raw = request()
        raw.update(workers=1, max_candidates=1,
                   opponent_policies=['experienced', 'bait_heavy', 'nuke_heavy'],
                   opponent_policy_weights={'experienced': 7, 'bait_heavy': 1.5, 'nuke_heavy': 1.5})
        catalog = Catalog.pinned()
        with patch('countercurrent.experiments.battle_cell', side_effect=cell):
            report = experiment_request(catalog, raw)
            row = report['results'][0]
            self.assertEqual(row['battery_utility_bounds'], [.7, .7])
            self.assertEqual(row['weighted_win_rate_bounds'], [.7, .7])
            self.assertEqual(row['per_style_win_rate_bounds']['experienced'], [1,1])
            self.assertEqual(row['per_style_win_rate_bounds']['bait_heavy'], [0,0])
            self.assertEqual(report['opponent_policy_weights']['experienced'], .7)
            summary = summarize(catalog, report)
            self.assertIn('Weighted win rate', summary)
            self.assertIn('bait_heavy', summary)
            raw['opponent_policy_weights'] = dict.fromkeys(raw['opponent_policies'], 1)
            equal = experiment_request(catalog, raw)['results'][0]['battery_utility_bounds'][0]
            self.assertAlmostEqual(equal, 1/3)

    def test_bad_weights_rejected(self):
        raw = request()
        raw.update(workers=1, max_candidates=1)
        for weights in ([], {}, {'unknown': 1}, {'shield_tree_cheap': 0}, {'shield_tree_cheap': -1},
                        {'shield_tree_cheap': True}, {'shield_tree_cheap': float('nan')}, {'shield_tree_cheap': float('inf')}):
            raw['opponent_policy_weights'] = weights
            with self.subTest(weights=weights), self.assertRaises(ValueError):
                experiment_request(Catalog.pinned(), raw)

    def test_experienced_looks_ahead_and_off_styles_keep_distinct_throws(self):
        for name in ('experienced', 'bait_heavy', 'nuke_heavy'):
            self.assertEqual(POLICIES[name].shield, 'outcome_tree')
            self.assertIn(name, capabilities(Catalog.pinned())['policy_ids'])
        a = side('a', (3, 0, 0), energy=0, shields=0)
        a = a.replace_member(replace(a.current, fast=replace(a.current.fast, turns=3)))
        b = side('b', (80, 0, 0), energy=60, shields=0)
        record = run_battle(a, b, STAY, POLICIES['experienced'], max_turns=8, chance_seed=0)
        self.assertIn('b:charge_lookahead:hold:turn=0', record.events)
        self.assertEqual(_charged_choice(b, POLICIES['bait_heavy']), CHIP)
        self.assertEqual(_charged_choice(b, POLICIES['nuke_heavy']), NUKE)

    def test_seeded_shield_errors_both_sides_and_replay_equivalence(self):
        policy = replace(STAY, shield='outcome_tree')
        # An explicit error can shield pure chip; case5 HP1 still never spends.
        for label in ('a','b'):
            kwargs = {'shield_error_rate_' + label: 1.0}
            config = ShieldTreeConfig(max_depth=1, **kwargs)
            a, b = side('a', moves=(CHIP,)), side('b', moves=(CHIP,))
            exact = run_battle(a,b,policy,policy,max_turns=1,chance_seed=4,
                               shield_tree_config=ShieldTreeConfig(max_depth=1))
            one = run_battle(a,b,policy,policy,max_turns=1,chance_seed=4,shield_tree_config=config)
            two = run_battle(a,b,policy,policy,max_turns=1,chance_seed=4,shield_tree_config=config,
                             _shield_tree_resume=False)
            self.assertEqual(one,two)
            self.assertNotEqual(one.events,exact.events)
            self.assertTrue(one.shield_tree['actual'].get('shield_errors',0))
        with self.assertRaises(ValueError):
            ShieldTreeConfig(shield_error_rate_a=1.1)

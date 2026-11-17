"""Mega extra attacks must survive strategy selection and frozen replay."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from countercurrent.adaptive_search import optimize_request
from countercurrent.catalog import Catalog
from countercurrent.charge_strategy import compare_charge_strategies
from countercurrent.execution_sensitivity import evaluate_execution
from countercurrent.experiment_cache import ExperimentCache
from countercurrent.experiments import experiment_request
from countercurrent.validation import freeze_discovery


def request():
    team = [
        {'species_id': 'greninja_mega', 'fast_move': 'WATER_SHURIKEN',
         'charged_moves': ['AERIAL_ACE', 'HYDRO_CANNON'], 'mega_level': 1},
        {'species_id': 'mimikyu', 'fast_move': 'SHADOW_CLAW',
         'charged_moves': ['SHADOW_SNEAK', 'PLAY_ROUGH']},
        {'species_id': 'forretress', 'fast_move': 'VOLT_SWITCH',
         'charged_moves': ['SAND_TOMB', 'ROCK_TOMB']},
    ]
    return {'format_id': 'Mega Halloween Cup', 'ruleset_id': 'mega_halloween_1500_v1',
            'mode': 'review', 'team': team, 'max_candidates': 1,
            'scenarios': [{'id': 'mirror', 'basis': 'hypothesis', 'team': deepcopy(team)}],
            'own_policies': ['shield_tree_cheap'], 'opponent_policies': ['shield_tree_cheap'],
            'seeds': [0], 'max_battles': 1000}


class MegaChargeStrategyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def test_joint_space_includes_all_seven_mega_move_subsets(self):
        raw = {**request(), 'charge_strategy_mode': 'all_subsets'}
        row = experiment_request(self.catalog, raw)['results'][0]
        strategies = row['strategy_results']
        self.assertEqual(len(strategies), 7 * 3 * 3)
        self.assertEqual(row['total_cells'], 126)
        mega_masks = {tuple(s['charge_allowlists'][0]) for s in strategies}
        self.assertIn(('SURF_PLUS',), mega_masks)
        self.assertIn(('AERIAL_ACE', 'HYDRO_CANNON', 'SURF_PLUS'), mega_masks)
        frozen = freeze_discovery(self.catalog, experiment_request(self.catalog, raw))
        self.assertEqual(frozen['teams'][0]['charge_allowlists'], row['best_tested_charge_allowlists'])

    def test_explicit_ordinary_only_mask_actually_excludes_extra_attack(self):
        raw = request()
        raw['charge_allowlists'] = [list(b['charged_moves']) for b in raw['team']]
        report = experiment_request(self.catalog, raw)
        original = report['results'][0]
        self.assertFalse(any(e.startswith('a:charge:SURF_PLUS:')
                             for c in original['cells'] for e in c['result']['events']))
        execution = evaluate_execution(self.catalog, report,
            {'profiles': [{'id': 'zero'}], 'execution_seeds': [0]})
        ideal = execution['teams_in_frozen_discovery_order'][0]['ideal_cells']
        self.assertEqual([c['result'] for c in original['cells']], [c['result'] for c in ideal])

    def test_full_extra_attack_commitment_replays_identically_with_and_without_cache(self):
        raw = request()
        raw['charge_allowlists'] = [
            ['AERIAL_ACE', 'HYDRO_CANNON', 'SURF_PLUS'],
            ['SHADOW_SNEAK', 'PLAY_ROUGH'], ['SAND_TOMB', 'ROCK_TOMB']]
        profile = {'profiles': [{'id': 'zero'}], 'execution_seeds': [0]}
        with tempfile.TemporaryDirectory() as directory, ExperimentCache(Path(directory) / 'cells.sqlite3') as cache:
            parent = experiment_request(self.catalog, raw, cache=cache)
            cached = evaluate_execution(self.catalog, parent, profile, cache=cache)
            fresh = evaluate_execution(self.catalog, parent, profile)
            self.assertEqual(cached, fresh)
        row = fresh['teams_in_frozen_discovery_order'][0]
        expected = [c['result'] for c in parent['results'][0]['cells']]
        self.assertEqual(expected, [c['result'] for c in row['ideal_cells']])
        self.assertEqual(expected, [c['result'] for c in row['profiles'][0]['cells']])
        self.assertTrue(any(e.startswith('a:charge:SURF_PLUS:') for c in expected for e in c['events']))

    def test_real_mega_strategy_workload_is_checked_before_battles(self):
        raw = {**request(), 'charge_strategy_mode': 'all_subsets', 'max_battles': 125}
        with patch('countercurrent.experiments.battle_cell') as battle:
            with self.assertRaisesRegex(ValueError, '126 cells'):
                experiment_request(self.catalog, raw)
            battle.assert_not_called()

    def test_standalone_and_joint_search_enumerate_same_effective_equipment(self):
        raw = {**request(), 'charge_strategy_mode': 'all_subsets'}
        joint = experiment_request(self.catalog, raw)['results'][0]
        standalone = {k: deepcopy(v) for k, v in raw.items() if k in {
            'format_id', 'ruleset_id', 'team', 'scenarios', 'own_policies', 'opponent_policies', 'seeds'}}
        standalone.update(schema_version=1,
            restricted_charged_moves=[list(b['charged_moves']) for b in raw['team']])
        compared = compare_charge_strategies(self.catalog, standalone)
        self.assertEqual(compared['equipped_move_subsets'], 63)
        self.assertEqual(compared['cell_visits_including_cache_reuse'], 126)
        full = next(s for s in compared['strategy_results'] if s['all_equipped_moves_available_to_policy'])
        self.assertIn('SURF_PLUS', full['allowed_charged_moves'][0])
        best = next(s for s in compared['strategy_results'] if s['strategy_id'] == compared['expanded_best_strategy_id'])
        self.assertEqual(joint['battery_utility_bounds'], best['battery_utility_bounds'])

    def test_exhaustive_optimizer_counts_mega_masks_in_every_order(self):
        raw = request()
        raw.pop('mode'); team = raw.pop('team')
        raw.update(mode='search', max_candidates=6, max_battles=756,
                   charge_strategy_mode='all_subsets',
                   anchors=[{**b, 'lock_moves': True} for b in team])
        report = optimize_request(self.catalog, {'experiment': raw, 'rounds': 3})
        self.assertEqual(report['battery_cells'], 756)
        self.assertEqual(report['optimization']['unique_declared_cells'], 756)
        self.assertTrue(report['coverage']['exhaustive_in_declared_modelable_pool'])


if __name__ == '__main__':
    unittest.main()

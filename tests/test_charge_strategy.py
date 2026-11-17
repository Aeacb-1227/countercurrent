from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.charge_strategy import compare_charge_strategies, main
from countercurrent.experiment_cache import ExperimentCache
from countercurrent.experiments import battle_cell, parse_team

ROOT = Path(__file__).resolve().parents[1]


def request():
    r = json.loads((ROOT / 'examples/charge-strategy-hypothesis.json').read_text())
    r.update(own_policies=['shield_tree_cheap', 'shield_tree_overfarm'], opponent_policies=['shield_tree_cheap'], seeds=[0])
    return r


class ChargeStrategyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()
        cls.result = compare_charge_strategies(cls.catalog, request())

    def test_complete_nested_strategy_space_and_all_cells_are_retained(self):
        r = self.result
        self.assertEqual((r['equipped_move_subsets'], r['evaluated_strategies'], r['cell_visits_including_cache_reuse']), (3, 6, 12))
        self.assertEqual(sum(len(row['cells']) for row in r['strategy_results']), 12)
        rows = {row['strategy_id']: row for row in r['strategy_results']}
        old, expanded = rows[r['restricted_best_strategy_id']], rows[r['expanded_best_strategy_id']]
        self.assertTrue(r['expanded_objective_not_worse_than_restricted'])
        def objective(row):
            return row['robust_tested_strategy_lower_bound'], row['battery_utility_bounds'][0]
        self.assertGreaterEqual(objective(expanded), objective(old))
        self.assertEqual(len([row for row in rows.values() if row['restricted_comparator_strategy']]), 2)
        self.assertEqual(len([row for row in rows.values() if row['all_equipped_moves_available_to_policy']]), 2)
        self.assertTrue(r['strategy_frozen_across_battery'])
        self.assertFalse(r['contingent_strategy_space_exhausted'])
        self.assertFalse(r['build_costs_modeled'])
        self.assertFalse(r['eligible_for_strategic_ranking'])

    def test_source_backed_fixed_policy_regression_is_preserved_and_ignore_move_remains_feasible(self):
        r = self.result
        fixed = next(row for row in r['fixed_policy_comparisons'] if row['policy'] == 'shield_tree_cheap')
        self.assertLess(fixed['paired_delta_bounds_same_policy'][0], 0)
        rows = {row['strategy_id']: row for row in r['strategy_results']}
        old = rows[fixed['restricted_strategy_id']]
        naive = rows[fixed['all_equipped_strategy_id']]
        self.assertGreater(old['battery_utility_bounds'][0], naive['battery_utility_bounds'][0])
        self.assertTrue(all(row['result']['status'] == 'resolved' for row in old['cells'] + naive['cells']))
        self.assertEqual(old['allowed_charged_moves'][0], ['EARTHQUAKE'])
        self.assertEqual(r['team'][0]['charged_moves'], ['ACID_SPRAY', 'EARTHQUAKE'])

    def test_restricted_equipped_policy_matches_physically_single_move_engine_cells(self):
        r = self.result
        physical = deepcopy(r['team'])
        for build, moves in zip(physical, r['restricted_charged_moves']):
            build['charged_moves'] = moves
        own = parse_team(self.catalog, physical)
        opponent = parse_team(self.catalog, request()['scenarios'][0]['team'])
        for row in r['strategy_results']:
            if not row['restricted_comparator_strategy']:
                continue
            for cell in row['cells']:
                actual = battle_cell(self.catalog, own, opponent, row['policy'], cell['opponent_policy'],
                                     cell['seed'], cell['cmp_tie'], 900, load_reference_cpm())
                self.assertEqual(cell['result'], actual)
        self.assertEqual(len(r['team'][0]['charged_moves']), 2)

    def test_complete_cache_reuse_and_request_snapshot(self):
        raw = request(); original = deepcopy(raw)
        with tempfile.TemporaryDirectory() as directory, ExperimentCache(Path(directory) / 'cache.sqlite3') as cache:
            first = compare_charge_strategies(self.catalog, raw, cache=cache)
            second = compare_charge_strategies(self.catalog, raw, cache=cache)
            self.assertEqual(first, second)
            self.assertEqual(cache.hits, first['cell_visits_including_cache_reuse'])
        raw['team'][0]['charged_moves'].clear()
        self.assertEqual(first['request'], original)

    def test_unknown_outcomes_preserve_bounds_and_fixed_policy_deltas(self):
        raw = request(); raw['max_turns'] = 1
        r = compare_charge_strategies(self.catalog, raw)
        for row in r['strategy_results']:
            self.assertEqual(row['battery_utility_bounds'], [0, 1])
            self.assertEqual(row['resolved_cells'], 0)
        for row in r['fixed_policy_comparisons']:
            self.assertEqual(row['paired_delta_bounds_same_policy'], [-1, 1])
        raw['restricted_charged_moves'][0] = raw['team'][0]['charged_moves'][:]
        same = compare_charge_strategies(self.catalog, raw)
        self.assertTrue(all(row['paired_delta_bounds_same_policy'] == [0, 0] for row in same['fixed_policy_comparisons']))

    def test_full_team_action_space_covers_all_27_masks_not_only_one_slot(self):
        raw = request(); raw.update(max_turns=1)
        raw['team'][1]['charged_moves'].append('SUPER_POWER')
        raw['team'][2]['charged_moves'].append('DRAGON_PULSE')
        r = compare_charge_strategies(self.catalog, raw)
        self.assertEqual(r['equipped_move_subsets'], 27)
        self.assertEqual(r['evaluated_strategies'], 54)
        self.assertEqual(r['cell_visits_including_cache_reuse'], 108)
        masks = {tuple(tuple(row) for row in strategy['allowed_charged_moves']) for strategy in r['strategy_results']}
        self.assertEqual(len(masks), 27)

    def test_budget_malformed_equipment_and_cancellation_fail_before_cells(self):
        variants = []
        for key, value in (('schema_version', True), ('cp_cap', 2500), ('seeds', [True]),
                           ('max_cells', 1), ('restricted_charged_moves', [['STONE_EDGE'], [], ['SKY_ATTACK']]),
                           ('restricted_charged_moves', [['STONE_EDGE'], ['SKY_ATTACK'], ['SKY_ATTACK']])):
            raw = request(); raw[key] = value; variants.append(raw)
        for raw in variants:
            with self.subTest(raw=raw), patch('countercurrent.charge_strategy.battle_cell') as run:
                with self.assertRaises(ValueError):
                    compare_charge_strategies(self.catalog, raw)
                run.assert_not_called()
        with self.assertRaises(InterruptedError):
            compare_charge_strategies(self.catalog, request(), cancelled=lambda: True)

    def test_saved_cli_preserves_request_report_summary_manifest_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); source = root / 'request.json'; output = root / 'out'
            source.write_text(json.dumps(request()))
            args = ['--request', str(source), '--output-dir', str(output), '--db', str(root / 'cache.sqlite3')]
            with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                self.assertEqual(main(args), 0)
                self.assertEqual(main(args), 1)
            self.assertEqual(json.loads((output / 'request.json').read_text()), request())
            self.assertEqual(json.loads((output / 'report.json').read_text()), self.result)
            self.assertEqual(json.loads((output / 'manifest.json').read_text())['state'], 'complete')
            self.assertIn('Every strategy and cell is retained', (output / 'summary.md').read_text())


if __name__ == '__main__':
    unittest.main()

"""Optional public-history policy uses the shared scorer and frozen workflows."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from countercurrent.catalog import Catalog
from countercurrent.experiment_cache import ExperimentCache
from countercurrent.execution_sensitivity import evaluate_execution
from countercurrent.run_search import run_request
from countercurrent.validation import evaluate_frozen

ROOT = Path(__file__).resolve().parents[1]


class CatchGuardWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def request(self):
        raw = json.loads((ROOT / 'examples/review.json').read_text())
        raw.update(alternatives=[], max_candidates=1, seeds=[0],
                   own_policies=['shield_tree_catch_guard'], opponent_policies=['shield_tree_cheap'])
        return raw

    def test_saved_adapter_and_cache_retain_the_new_policy_results(self):
        raw = self.request()
        raw['own_policies'].append('shield_tree_bank')
        with tempfile.TemporaryDirectory() as directory, ExperimentCache(Path(directory) / 'cells.sqlite3') as cache:
            first = run_request(self.catalog, raw, cache=cache)
            second = run_request(self.catalog, raw, cache=cache)
        self.assertEqual(first['results'], second['results'])
        self.assertEqual(set(first['results'][0]['policy_results']), set(raw['own_policies']))
        self.assertFalse(first['human_behavior_model_used'])
        self.assertFalse(first['eligible_for_strategic_ranking'])

    def test_frozen_policy_and_zero_input_error_replay_keep_identical_trajectories(self):
        raw = self.request()
        parent = run_request(self.catalog, raw)
        execution = evaluate_execution(self.catalog, parent,
            {'profiles': [{'id': 'zero'}], 'execution_seeds': [0]})
        row = execution['teams_in_frozen_discovery_order'][0]
        self.assertEqual(row['frozen_policy'], 'shield_tree_catch_guard')
        self.assertEqual([c['result'] for c in parent['results'][0]['cells']],
                         [c['result'] for c in row['ideal_cells']])
        self.assertEqual([c['result'] for c in row['ideal_cells']],
                         [c['result'] for c in row['profiles'][0]['cells']])
        later = {'format_id': raw['format_id'], 'scenarios': deepcopy(raw['scenarios']),
                 'opponent_policies': ['shield_tree_cheap'], 'seeds': [0]}
        for scenario in later['scenarios']:
            scenario['id'] = 'later-' + scenario['id']
            scenario['team'].reverse()
        held = evaluate_frozen(self.catalog, parent, later)
        self.assertEqual(held['results_in_frozen_discovery_order_not_test_ranked'][0]['best_tested_policy'],
                         'shield_tree_catch_guard')


if __name__ == '__main__':
    unittest.main()

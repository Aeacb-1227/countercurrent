from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest

from countercurrent.catalog import Catalog
from countercurrent.experiments import experiment_request
from countercurrent.experiment_cache import ExperimentCache
from countercurrent.run_search import main
from countercurrent.validation import evaluate_frozen

ROOT = Path(__file__).resolve().parents[1]


def request():
    raw = json.loads((ROOT / 'examples/charge-strategy-hypothesis.json').read_text())
    return {'mode': 'review', 'format_id': raw['format_id'], 'team': raw['team'], 'scenarios': raw['scenarios'],
            'alternatives': [], 'max_candidates': 1, 'own_policies': ['typed_pressure_protect', 'bank_for_coverage_protect'],
            'opponent_policies': raw['opponent_policies'], 'seeds': raw['seeds']}


class BankedPolicyWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def test_same_source_team_and_complete_battery_preserve_both_policy_results_and_cache(self):
        with tempfile.TemporaryDirectory() as directory, ExperimentCache(Path(directory) / 'cache.sqlite3') as cache:
            r = experiment_request(self.catalog, request(), cache=cache)
            again = experiment_request(self.catalog, request(), cache=cache)
            self.assertEqual(r['results'], again['results'])
            self.assertEqual(cache.hits, 16)
            row = r['results'][0]
            self.assertEqual(set(row['policy_results']), {'typed_pressure_protect', 'bank_for_coverage_protect'})
            self.assertEqual(row['total_cells'], 16)
            self.assertEqual(row['resolved_cells'], 16)
            self.assertFalse(row['eligible_for_strategic_ranking'])
            self.assertEqual(row['team'], request()['team'])

    def test_new_policy_freezes_on_holdout_without_reselection(self):
        raw = request(); raw['own_policies'] = ['bank_for_coverage_preserve']
        r = experiment_request(self.catalog, raw)
        later = json.loads((ROOT / 'examples/holdout.json').read_text())
        held = evaluate_frozen(self.catalog, r, later)
        self.assertFalse(held['policy_reselected_on_holdout'])
        self.assertTrue(all(row['best_tested_policy'] == 'bank_for_coverage_preserve'
                            for row in held['results_in_frozen_discovery_order_not_test_ranked']))
        self.assertEqual(held['frozen_discovery']['teams'][0]['team'], r['results'][0]['team'])

    def test_named_banking_policy_saved_cli_roundtrip(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); source = root / 'input.json'; source.write_text(json.dumps(request()))
            errors = StringIO()
            with redirect_stdout(StringIO()), redirect_stderr(errors):
                code = main(['--request', str(source), '--output-dir', str(root / 'out'), '--db', str(root / 'cache.sqlite3')])
            self.assertEqual(code, 0, errors.getvalue())
            saved = json.loads((root / 'out/report.json').read_text())
            self.assertIn('bank_for_coverage_protect', saved['results'][0]['policy_results'])
            self.assertEqual(json.loads((root / 'out/request.json').read_text()), request())

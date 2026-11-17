from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import tempfile
import time
import unittest

from countercurrent.catalog import Catalog
from countercurrent.app import Application
from countercurrent.experiments import experiment_request
from countercurrent.execution_sensitivity import evaluate_execution, main, summarize_execution
from countercurrent.experiment_cache import ExperimentCache

ROOT = Path(__file__).resolve().parents[1]


def nominal_request():
    r = json.loads((ROOT / 'examples/review.json').read_text())
    r.update(alternatives=[], max_candidates=1, own_policies=['shield_tree_cheap'],
             opponent_policies=['shield_tree_cheap'], seeds=[0])
    return r


def profile_request():
    return {'profiles': [{'id': 'zero'}, {'id': 'missed-inputs', 'miss_charge_probability': .5,
                         'miss_switch_probability': .5, 'miss_shield_probability': .5},
                         {'id': 'wrong-button', 'wrong_charge_probability': 1}],
            'execution_seeds': [3, 7], 'max_cells': 500}


class ExecutionSensitivityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()
        cls.discovery = experiment_request(cls.catalog, nominal_request())

    def test_zero_profile_exactly_matches_ideal_and_frozen_discovery_policy(self):
        r = evaluate_execution(self.catalog, self.discovery, profile_request())
        row = r['teams_in_frozen_discovery_order'][0]
        original = self.discovery['results'][0]
        self.assertEqual(row['team_id'], original['team_id'])
        self.assertEqual(row['frozen_policy'], original['best_tested_policy'])
        self.assertEqual(row['ideal_utility_bounds'], original['battery_utility_bounds'])
        self.assertEqual(row['profiles'][0]['paired_delta_bounds_vs_ideal'], [0, 0])
        self.assertEqual(row['profiles'][0]['utility_bounds'], row['ideal_utility_bounds'])
        ideal = {(c['scenario_id'], c['opponent_policy'], c['game_seed'], c['cmp_tie']): c['result']
                 for c in row['ideal_cells']}
        for cell in row['profiles'][0]['cells']:
            self.assertEqual(cell['result'], ideal[(cell['scenario_id'], cell['opponent_policy'], cell['game_seed'], cell['cmp_tie'])])
        self.assertFalse(r['policy_reselected'])
        self.assertFalse(r['human_execution_calibrated'])
        self.assertFalse(r['game_rng_shared_with_execution_rng'])

    def test_cache_reuse_preserves_every_pair_seed_and_disturbed_input_trace(self):
        with tempfile.TemporaryDirectory() as directory:
            with ExperimentCache(Path(directory) / 'cache.sqlite3') as cache:
                a = evaluate_execution(self.catalog, self.discovery, profile_request(), cache=cache)
                b = evaluate_execution(self.catalog, self.discovery, profile_request(), cache=cache)
                self.assertEqual(a, b)
                self.assertEqual(cache.hits, b['cell_visits_including_cache_reuse'])
        cells = a['teams_in_frozen_discovery_order'][0]['profiles'][1]['cells']
        self.assertTrue(any(':execution:' in e for c in cells for e in c['result']['events']))
        self.assertEqual({c['execution_seed'] for c in cells}, {3, 7})

    def test_budget_and_bad_profile_boundaries_fail_before_battles(self):
        with self.assertRaisesRegex(ValueError, 'requires.*cells'):
            evaluate_execution(self.catalog, self.discovery, {**profile_request(), 'max_cells': 1})
        for raw in ({'profiles': [{'id': 'ideal'}]}, {'profiles': [{'id': 'x', 'miss_charge_probability': True}]},
                    {'profiles': [{'id': 'x', 'wrong_charge_probability': True}]},
                    {'profiles': [{'id': 'x'}], 'execution_seeds': [[]]}, {'profiles': []}):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                evaluate_execution(self.catalog, self.discovery, raw)

    def test_wrong_button_profile_replays_frozen_strategy_and_cache_with_full_equipment(self):
        native = nominal_request()
        native['own_policies'] = ['shield_tree_overfarm']
        native['charge_allowlists'] = [[member['charged_moves'][0]] for member in native['team']]
        discovery = experiment_request(self.catalog, native)
        request = {'profiles': [{'id': 'wrong-button', 'wrong_charge_probability': 1}],
                   'execution_seeds': [7], 'max_cells': 500}
        with tempfile.TemporaryDirectory() as directory:
            with ExperimentCache(Path(directory) / 'cache.sqlite3') as cache:
                result = evaluate_execution(self.catalog, discovery, request, cache=cache)
                cached = evaluate_execution(self.catalog, discovery, request, cache=cache)
                self.assertEqual(result, cached)
                self.assertEqual(cache.hits, result['cell_visits_including_cache_reuse'])
                # The ideal cells are reusable, but changing the error rate must
                # compute separate disturbed cells instead of replaying rate=1.
                zero_request = deepcopy(request)
                zero_request['profiles'][0]['wrong_charge_probability'] = 0
                zero = evaluate_execution(self.catalog, discovery, zero_request, cache=cache)
        row = result['teams_in_frozen_discovery_order'][0]
        profile = row['profiles'][0]
        self.assertEqual(row['frozen_policy'], 'shield_tree_overfarm')
        self.assertEqual(row['frozen_charge_allowlists'], native['charge_allowlists'])
        self.assertEqual(row['team'], discovery['results'][0]['team'])
        self.assertEqual(profile['assumptions']['wrong_charge_probability'], 1)
        self.assertGreater(profile['input_error_events'].get('wrong_charge', 0), 0)
        self.assertTrue(all(cell['result']['status'] == 'resolved' for cell in profile['cells']))
        self.assertEqual(zero['teams_in_frozen_discovery_order'][0]['profiles'][0]['input_error_events'], {})
        self.assertFalse(result['policy_reselected'])
        self.assertFalse(result['human_execution_calibrated'])
        summary = summarize_execution(self.catalog, result)
        self.assertIn('Intended allowed charged moves by slot:', summary)
        self.assertIn('"wrong_charge_probability": 1', summary)

    def test_cancellation_is_explicit_and_original_inputs_stay_unchanged(self):
        request = profile_request(); saved = deepcopy(request)
        with self.assertRaises(InterruptedError):
            evaluate_execution(self.catalog, self.discovery, request, cancelled=lambda: True)
        self.assertEqual(request, saved)

    def test_saved_cli_preserves_complete_discovery_and_paired_report(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); source = root / 'discovery.json'; req = root / 'request.json'
            source.write_text(json.dumps(self.discovery)); req.write_text(json.dumps(profile_request()))
            output = root / 'run'; errors = StringIO()
            with redirect_stdout(StringIO()), redirect_stderr(errors):
                code = main(['--discovery', str(source), '--request', str(req), '--output-dir', str(output),
                             '--db', str(root / 'cache.sqlite3')])
            self.assertEqual(code, 0, errors.getvalue())
            self.assertEqual(json.loads((output / 'discovery.json').read_text()), self.discovery)
            self.assertEqual(json.loads((output / 'request.json').read_text()), profile_request())
            self.assertEqual(json.loads((output / 'manifest.json').read_text())['state'], 'complete')
            self.assertIn('Hypothetical own-input profiles', (output / 'summary.md').read_text())
            self.assertEqual((output / 'report.json').stat().st_mode & 0o777, 0o600)

    def test_async_api_job_uses_identical_execution_comparison(self):
        with tempfile.TemporaryDirectory() as directory:
            app = Application(directory, catalog=self.catalog)
            try:
                expected = evaluate_execution(self.catalog, self.discovery, profile_request())
                response = app.call('/api/execution-sensitivity',
                                    {'discovery': self.discovery, 'request': profile_request()})
                deadline = time.monotonic() + 10
                while time.monotonic() < deadline:
                    job = app.job(response['job_id'])
                    if job['status'] not in ('queued', 'running'):
                        break
                    time.sleep(.01)
                self.assertEqual(job['status'], 'complete', job['error'])
                self.assertEqual(job['result'], expected)
                self.assertEqual(job['done'], job['total'])
            finally:
                app.close()


if __name__ == '__main__':
    unittest.main()

"""Complete saved/native/API/frozen paths for public survival decisions."""
from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import tempfile
import time
import unittest

from countercurrent.app import Application
from countercurrent.catalog import Catalog
from countercurrent.engine_contract import capabilities
from countercurrent.experiment_cache import ExperimentCache
from countercurrent.execution_sensitivity import evaluate_execution
from countercurrent.run_search import main, run_request
from countercurrent.run_search import budget_request
from countercurrent.validation import evaluate_frozen

ROOT = Path(__file__).resolve().parents[1]


def request():
    raw = json.loads((ROOT / 'examples/survival-review.json').read_text())
    raw.update(own_policies=['shield_tree_survival_overfarm'], opponent_policies=['shield_tree_cheap'], seeds=[0])
    return raw


class SurvivalWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def test_same_complete_results_through_python_saved_cli_and_cache(self):
        raw = request()
        raw['own_policies'] += ['shield_tree_bank', 'shield_tree_endgame']
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with ExperimentCache(root / 'cache.sqlite3') as cache:
                first = run_request(self.catalog, raw, cache=cache)
                second = run_request(self.catalog, raw, cache=cache)
                self.assertEqual(first['results'], second['results'])
                self.assertEqual(cache.hits, sum(len(row['cells']) for row in first['results']))
            source = root / 'request.json'; source.write_text(json.dumps(raw))
            with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                code = main(['--request', str(source), '--output-dir', str(root / 'saved'),
                             '--db', str(root / 'saved.sqlite3')])
            self.assertEqual(code, 0)
            saved = json.loads((root / 'saved/report.json').read_text())
            self.assertEqual(first['results'], saved['results'])
            self.assertEqual(json.loads((root / 'saved/request.json').read_text()), raw)
            self.assertEqual(json.loads((root / 'saved/manifest.json').read_text())['state'], 'complete')
            self.assertEqual(set(first['results'][0]['policy_results']), set(raw['own_policies']))
            self.assertTrue(all(c['result']['status'] == 'resolved' for c in saved['results'][0]['cells']))
            self.assertTrue(any(':survival:' in event for c in saved['results'][0]['cells']
                                for event in c['result']['events']))

    def test_survival_discovery_presets_preserve_the_complete_battery_and_fit_budgets(self):
        preset = json.loads((ROOT / 'examples/agent-survival-open.json').read_text())
        original = json.loads((ROOT / 'examples/agent-open-legacy.json').read_text())
        a, b = preset['request']['experiment'], original['request']['experiment']
        self.assertEqual(a['scenarios'], b['scenarios'])
        self.assertEqual(a['opponent_policies'], b['opponent_policies'])
        self.assertEqual(a['seeds'], b['seeds'])
        self.assertTrue(set(b['own_policies']) <= set(a['own_policies']))
        self.assertTrue({'shield_tree_survival', 'shield_tree_survival_overfarm'} <= set(a['own_policies']))
        for profile, expected in (('quick', 3456), ('standard', 18432), ('broad', 57600)):
            effective = budget_request(preset, profile)
            e = effective['request']['experiment']
            cells = e['max_candidates'] * len(e['scenarios']) * len(e['own_policies']) * len(e['opponent_policies']) * len(e['seeds']) * 2
            self.assertEqual(cells, expected)
            self.assertLessEqual(cells, e['max_battles'])
            self.assertEqual(e['own_policies'], a['own_policies'])

    def test_both_commitment_modes_freeze_through_holdout_and_zero_error_execution(self):
        for mode in ('all_subsets', 'shield_phases'):
            with self.subTest(mode=mode):
                raw = request(); raw['charge_strategy_mode'] = mode
                for member in raw['team'][1:]: member['charged_moves'] = member['charged_moves'][:1]
                parent = run_request(self.catalog, raw)
                selected = parent['results'][0]
                execution = evaluate_execution(self.catalog, parent,
                    {'profiles': [{'id': 'zero'}], 'execution_seeds': [0]})
                row = execution['teams_in_frozen_discovery_order'][0]
                self.assertEqual(row['frozen_policy'], 'shield_tree_survival_overfarm')
                self.assertEqual([c['result'] for c in row['ideal_cells']],
                                  [c['result'] for c in row['profiles'][0]['cells']])
                if 'best_tested_charge_phases' in selected:
                    self.assertEqual(row['frozen_charge_phases'], selected['best_tested_charge_phases'])
                else:
                    self.assertEqual(row['frozen_charge_allowlists'], selected['best_tested_charge_allowlists'])
                later = json.loads((ROOT / 'examples/holdout.json').read_text())
                later.update(format_id=raw['format_id'], opponent_policies=['shield_tree_survival'], seeds=[1])
                holdout = evaluate_frozen(self.catalog, parent, later)
                actual = holdout['results_in_frozen_discovery_order_not_test_ranked'][0]
                self.assertEqual(actual['best_tested_policy'], selected['best_tested_policy'])
                self.assertFalse(holdout['policy_reselected_on_holdout'])

    def test_async_generic_api_uses_the_same_policy_and_results(self):
        envelope = {'schema_version': 1, 'kind': 'experiment', 'request': request()}
        expected = run_request(self.catalog, envelope)
        with tempfile.TemporaryDirectory() as directory:
            app = Application(directory, catalog=self.catalog)
            try:
                response = app.call('/api/team-builder', envelope)
                deadline = time.monotonic() + 15
                while time.monotonic() < deadline:
                    job = app.job(response['job_id'])
                    if job['status'] not in ('queued', 'running'): break
                    time.sleep(.01)
                self.assertEqual(job['status'], 'complete', job['error'])
                self.assertEqual(job['result']['results'], expected['results'])
                self.assertEqual(job['done'], job['total'])
            finally:
                app.close()

    def test_all_eight_rulesets_reach_the_survival_scorer_without_hidden_build_stats(self):
        scopes = [('ordinary_little_500_v1', 'little-hypothesis', ('torchic', 'bronzor', 'cottonee')),
                  ('ordinary_great_1500_v1', 'great-hypothesis', ('quagsire', 'melmetal', 'altaria')),
                  ('ordinary_ultra_2500_v1', 'ultra-hypothesis', ('quagsire', 'melmetal', 'altaria')),
                  ('ordinary_master_uncapped_v1', 'master-hypothesis', ('quagsire', 'melmetal', 'altaria')),
                  ('mega_great_1500_v1', 'mega-great-hypothesis', ('beedrill_mega', 'quagsire', 'melmetal')),
                  ('mega_ultra_2500_v1', 'mega-ultra-hypothesis', ('beedrill_mega', 'quagsire', 'melmetal')),
                  ('mega_master_uncapped_v1', 'mega-master-hypothesis', ('beedrill_mega', 'quagsire', 'melmetal')),
                  ('mega_halloween_1500_v1', 'mega-halloween-hypothesis', ('beedrill_mega', 'toxapex', 'mandibuzz'))]
        for rules, label, species in scopes:
            with self.subTest(rules=rules):
                team = []
                for i, sid in enumerate(species):
                    p = self.catalog.species[sid]
                    build = dict(species_id=sid, fast_move=p['fastMoves'][0], charged_moves=p['chargedMoves'][:1])
                    if 'master' in rules: build.update(ivs=[15, 15, 15], level=51 if i == 0 else 50)
                    if 'supermega' in p.get('tags', ()): build['mega_level'] = 4
                    team.append(build)
                raw = dict(mode='review', format_id=label, ruleset_id=rules, eligibility_mode='source_all',
                    team=team, alternatives=[], max_candidates=1, max_turns=4,
                    own_policies=['shield_tree_survival_overfarm'], opponent_policies=['shield_tree_cheap'], seeds=[0],
                    scenarios=[dict(id='fictional-scope', basis='hypothesis', team=deepcopy(team))])
                result = run_request(self.catalog, raw)
                cells = result['results'][0]['cells']
                self.assertTrue(all(c['result']['status'] in ('resolved', 'incomplete') for c in cells))
                self.assertTrue(any(':survival:' in e for c in cells for e in c['result']['events']))
        scope = capabilities(self.catalog)['public_survival_forecast']
        self.assertTrue(scope['available'])
        self.assertFalse(scope['uses_hidden_opponent_build_or_intent'])
        self.assertFalse(scope['independent_game_validation'])


if __name__ == '__main__':
    unittest.main()

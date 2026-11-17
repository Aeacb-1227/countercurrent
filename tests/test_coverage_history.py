from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from countercurrent.catalog import Catalog
from countercurrent.coverage_history import continuation_request, combine_discovery
from countercurrent.experiment_cache import ExperimentCache
from countercurrent.run_search import main, run_request
from countercurrent.validation import freeze_discovery

ROOT=Path(__file__).resolve().parents[1]
FORMS=['quagsire','melmetal','altaria','dunsparce','feraligatr','whimsicott']


def request():
    raw=json.loads((ROOT/'examples/core-search.json').read_text())
    raw.pop('anchors')
    raw.update(max_candidates=1,candidate_species=FORMS,sampling='balanced',max_battles=5000,
               own_policies=['shield_tree_cheap'],opponent_policies=['shield_tree_cheap'],seeds=[0])
    return {'schema_version':1,'kind':'experiment','request':raw}


class CoverageHistoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog=Catalog.pinned()

    def test_continuation_covers_missing_forms_and_preserves_prior_finalists(self):
        payload=request()
        before=deepcopy(payload)
        previous=run_request(self.catalog,payload)
        effective=continuation_request(self.catalog,payload,previous)
        current=run_request(self.catalog,effective)
        self.assertEqual(payload,before)
        first={m['species_id'] for row in previous['results'] for m in row['team']}
        second={m['species_id'] for row in current['results'] for m in row['team']}
        self.assertEqual(first|second,set(FORMS))
        self.assertFalse(first&second)
        with tempfile.TemporaryDirectory() as temp,ExperimentCache(Path(temp)/'cache.sqlite3') as cache:
            combined=combine_discovery(self.catalog,current,previous,effective,cache=cache)
        self.assertEqual({row['team_id'] for row in combined['results']},
                         {row['team_id'] for row in (*previous['results'],*current['results'])})
        self.assertIsNone(combined['original_team_id'])
        self.assertEqual(combined['interface']['request_schema_version'],1)
        self.assertTrue(combined['coverage']['form_coverage']['all_eligible_forms_represented_cumulatively'])
        self.assertEqual(combined['discovery_history']['evaluated_form_ids'],sorted(FORMS))
        freeze_discovery(self.catalog,combined)

    def test_stale_dependencies_changed_battery_and_changed_pool_are_rejected(self):
        payload=request()
        previous=run_request(self.catalog,payload)
        stale=deepcopy(previous)
        stale['dependencies']['engine_sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'stale'):
            continuation_request(self.catalog,payload,stale)
        for field,value in [('seeds',[1]),('format_id','different'),('candidate_species',FORMS[:-1])]:
            changed=deepcopy(payload)
            changed['request'][field]=value
            with self.subTest(field=field),self.assertRaisesRegex(ValueError,'same declared'):
                continuation_request(self.catalog,changed,previous)

    def test_budget_and_search_seed_can_change_without_changing_battery(self):
        payload=request()
        previous=run_request(self.catalog,payload)
        changed=deepcopy(payload)
        changed['request'].update(max_candidates=2,search_seed=9,max_battles=10000)
        effective=continuation_request(self.catalog,changed,previous)
        self.assertEqual(effective['request']['search_seed'],9)
        self.assertEqual(len(effective['request']['prior_forms']),3)

    def test_reevaluation_budget_cannot_silently_drop_scenarios(self):
        payload=request()
        payload['request']['max_battles']=4
        previous=run_request(self.catalog,payload)
        effective=continuation_request(self.catalog,payload,previous)
        current=run_request(self.catalog,effective)
        with patch('countercurrent.coverage_history.experiment_request',side_effect=AssertionError('No budget')):
            with self.assertRaisesRegex(ValueError,'exceeding max_battles'):
                combine_discovery(self.catalog,current,previous,effective)

    def test_cli_saves_parent_batch_combined_report_and_holdout(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'request.json'
            path.write_text(json.dumps(request()))
            first=Path(temp)/'first'
            second=Path(temp)/'second'
            db=Path(temp)/'cache.sqlite3'
            errors=StringIO()
            with redirect_stdout(StringIO()),redirect_stderr(errors):
                self.assertEqual(main(['--request',str(path),'--output-dir',str(first),'--db',str(db)]),0,errors.getvalue())
                self.assertEqual(main(['--request',str(path),'--continue-report',str(first/'report.json'),
                                       '--output-dir',str(second),'--db',str(db),'--holdout',str(ROOT/'examples/holdout.json')]),0,errors.getvalue())
            self.assertTrue((second/'prior-report.json').exists())
            batch=json.loads((second/'batch-report.json').read_text())
            combined=json.loads((second/'report.json').read_text())
            manifest=json.loads((second/'manifest.json').read_text())
            held=json.loads((second/'holdout.json').read_text())
            self.assertEqual(len(batch['results']),1)
            self.assertEqual(len(combined['results']),2)
            self.assertEqual(len(held['results_in_frozen_discovery_order_not_test_ranked']),2)
            self.assertFalse(held['policy_reselected_on_holdout'])
            self.assertEqual(manifest['state'],'complete')
            self.assertEqual(manifest['batch_report_file'],'batch-report.json')
            self.assertIn('Cumulative discovery coverage: 6/6',(second/'summary.md').read_text())

    def test_failed_combination_keeps_completed_batch_and_partial_manifest(self):
        payload=request()
        payload['request']['max_battles']=4
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'request.json'
            path.write_text(json.dumps(payload))
            prior=Path(temp)/'prior.json'
            prior.write_text(json.dumps(run_request(self.catalog,payload)))
            output=Path(temp)/'run'
            with redirect_stdout(StringIO()),redirect_stderr(StringIO()):
                code=main(['--request',str(path),'--continue-report',str(prior),'--output-dir',str(output),
                           '--db',str(Path(temp)/'cache.sqlite3')])
            self.assertEqual(code,1)
            self.assertTrue((output/'batch-report.json').exists())
            self.assertTrue((output/'report.json').exists())
            self.assertEqual(json.loads((output/'manifest.json').read_text())['state'],'discovery_complete')

class ExactBuildContinuationTests(unittest.TestCase):
    def test_exact_candidate_pool_can_continue_without_becoming_review_input(self):
        from countercurrent.experiments import experiment_request
        from countercurrent.coverage_history import continuation_request,combine_discovery
        from test_experiments import request,team
        catalog=Catalog.pinned();raw=request();raw.update(mode='search',max_candidates=2,max_battles=50)
        raw.pop('team');raw['candidate_builds']=team()
        previous=experiment_request(catalog,raw)
        effective=continuation_request(catalog,raw,previous)
        current=experiment_request(catalog,effective)
        combined=combine_discovery(catalog,current,previous,effective)
        self.assertTrue(combined['results'])
        self.assertNotIn('candidate_builds',combined['request'])
        self.assertEqual(combined['discovery_history']['source_request']['candidate_builds'],raw['candidate_builds'])

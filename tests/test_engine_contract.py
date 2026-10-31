from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from countercurrent.app import Application
from countercurrent.catalog import Catalog
from countercurrent.engine_contract import capabilities, normalize_request
from countercurrent.run_search import main, run_request

ROOT=Path(__file__).resolve().parents[1]


class VersionedContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog=Catalog.pinned()

    def test_versioned_native_result_equivalence_and_input_preservation(self):
        raw=json.loads((ROOT/'examples/review.json').read_text())
        raw.update(max_candidates=1,own_policies=['protect_cheap'],opponent_policies=['protect_cheap'],seeds=[0])
        envelope={'schema_version':1,'kind':'experiment','request':raw}
        before=deepcopy(envelope)
        plain=run_request(self.catalog,raw)
        versioned=run_request(self.catalog,envelope)
        self.assertEqual(envelope,before)
        self.assertEqual(versioned.pop('interface'),{'request_schema_version':1,'kind':'experiment'})
        self.assertEqual(versioned,plain)

    def test_future_versions_wrong_types_and_nesting_are_rejected_before_engine(self):
        base={'schema_version':1,'kind':'experiment','request':{}}
        for version in (0,2,True,1.0,'1',None):
            with self.subTest(version=version),self.assertRaisesRegex(ValueError,'schema_version'):
                normalize_request({**base,'schema_version':version})
        with self.assertRaisesRegex(ValueError,'Nested'):
            normalize_request({**base,'request':base})
        with self.assertRaisesRegex(ValueError,'body must be an object'):
            normalize_request({**base,'request':[]})

    def test_unknown_fields_kinds_and_route_mismatch_do_not_silently_fall_back(self):
        base={'schema_version':1,'kind':'experiment','request':{}}
        with self.assertRaises(ValueError):
            normalize_request({**base,'typo':True})
        for kind in ('future',[],None):
            with self.subTest(kind=kind),self.assertRaisesRegex(ValueError,'Search kind'):
                normalize_request({**base,'kind':kind})
        with self.assertRaisesRegex(ValueError,'does not match'):
            normalize_request(base,kind='guided')

    def test_capability_cli_does_not_start_battles_or_create_a_cache(self):
        output=StringIO()
        with patch('countercurrent.run_search.ExperimentCache',side_effect=AssertionError('No cache needed')),redirect_stdout(output):
            self.assertEqual(main(['--capabilities']),0)
        result=json.loads(output.getvalue())
        self.assertEqual(result,capabilities(self.catalog))
        self.assertEqual(result['supported_cp_caps'],[500,1500,2500,None])
        self.assertFalse(result['evidence_gates']['eligible_for_strategic_ranking'])
        self.assertFalse(result['catalog']['presence_proves_model_support_or_live_legality'])
        self.assertIn('protect_cheap',result['policy_ids'])
        self.assertIn('belief_action_protect', result['policy_ids'])
        self.assertFalse(result['belief_action_default'])
        self.assertEqual(result['opponent_belief_schema_version'], 1)
        self.assertEqual(result['blocked_pending_owner_evidence'], [
            'issue_29_independent_mechanics_validation',
            'permissioned_real_gbl_logs',
            'human_execution_rates',
            'human_decision_calibration',
            'current_meta_teams'])

    def test_versioned_saved_owned_search_retains_the_envelope(self):
        raw=json.loads((ROOT/'examples/core-search.json').read_text())
        raw.update(max_candidates=1,own_policies=['protect_cheap'],opponent_policies=['protect_cheap'],seeds=[0])
        envelope={'schema_version':1,'kind':'experiment','request':raw}
        roster={'flags':[{'species_id':sid,'ownership_state':'owned_confirmed'} for sid in ['quagsire','melmetal','altaria']],'specimens':[]}
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'input.json'
            path.write_text(json.dumps(envelope))
            roster_path=Path(temp)/'roster.json'
            roster_path.write_text(json.dumps(roster))
            output=Path(temp)/'run'
            errors=StringIO()
            with redirect_stdout(StringIO()),redirect_stderr(errors):
                code=main(['--request',str(path),'--roster',str(roster_path),'--owned-forms-only',
                           '--output-dir',str(output),'--db',str(Path(temp)/'cache.sqlite3')])
            self.assertEqual(code,0,errors.getvalue())
            self.assertEqual(json.loads((output/'input-request.json').read_text()),envelope)
            effective=json.loads((output/'request.json').read_text())
            self.assertEqual(effective['schema_version'],1)
            self.assertEqual(effective['request']['candidate_species'],['altaria','melmetal','quagsire'])
            self.assertEqual(json.loads((output/'report.json').read_text())['interface']['request_schema_version'],1)

    def test_generic_http_operation_requires_supported_version_before_queuing(self):
        with tempfile.TemporaryDirectory() as temp:
            app=Application(temp,catalog=self.catalog)
            try:
                for payload in ({'mode':'search'}, {'schema_version':2,'kind':'experiment','request':{}}):
                    with self.subTest(payload=payload),self.assertRaises(ValueError):
                        app.call('/api/team-builder',payload)
                self.assertEqual(app.jobs,{})
            finally:
                app.close()

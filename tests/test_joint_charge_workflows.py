"""Real saved/adapted workflows for finite team and move-use selection."""
from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from countercurrent.app import Application
from countercurrent.catalog import Catalog
from countercurrent.experiments import source_pool
from countercurrent.guided_search import guided_request
from countercurrent.run_search import main, run_request
from countercurrent.search_quality import benchmark_request
from test_joint_charge_search import request

class JointChargeWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.catalog=Catalog.pinned()

    def test_python_cli_and_authenticated_api_dispatch_retain_same_strategies(self):
        raw=request();envelope={'schema_version':1,'kind':'experiment','request':raw}
        expected=run_request(self.catalog,envelope)
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);source=root/'input.json';source.write_text(json.dumps(envelope))
            with redirect_stdout(StringIO()),redirect_stderr(StringIO()):
                code=main(['--request',str(source),'--output-dir',str(root/'saved'),'--db',str(root/'cells.sqlite')])
            self.assertEqual(code,0)
            saved=json.loads((root/'saved/report.json').read_text())
            self.assertEqual(saved['results'],expected['results'])
            self.assertIn('Frozen move-use commitment', (root/'saved/summary.md').read_text())
            app=Application(root/'http',catalog=self.catalog)
            try:
                submitted=app.call('/api/team-builder',envelope)
                end=time.monotonic()+10
                while True:
                    job=app.job(submitted['job_id'])
                    if job['status'] not in {'running','queued'}:break
                    self.assertLess(time.monotonic(),end);time.sleep(.01)
                self.assertEqual(job['status'],'complete',job.get('error'))
                self.assertEqual(job['result']['results'],expected['results'])
            finally:app.close()

    def test_guided_opponents_remain_unconditioned_by_move_commitments(self):
        raw=request();raw.pop('scenarios');raw.pop('alternatives')
        raw.update(mode='search',max_candidates=2,max_turns=1,max_battles=1000,
                   candidate_species=['quagsire','altaria','melmetal'])
        raw['anchors']=[{**b,'lock_moves':True} for b in raw.pop('team')]
        payload={'experiment':raw,'rounds':1,'scenario_count':1}
        pool=source_pool(self.catalog,['quagsire','altaria','melmetal','dunsparce'])
        with patch('countercurrent.guided_search.source_pool',return_value=pool):
            subsets=guided_request(self.catalog,payload)
            default=deepcopy(payload);default['experiment']['charge_strategy_mode']='full_equipment'
            all_equipped=guided_request(self.catalog,default)
        self.assertEqual(subsets['request']['scenarios'],all_equipped['request']['scenarios'])
        self.assertEqual(subsets['battery_cells'],3*all_equipped['battery_cells'])
        self.assertTrue(all(len(row['strategy_results'])==3 for row in subsets['results']))

    def test_exhaustive_search_quality_includes_exact_joint_strategy_workload(self):
        raw=request();raw.pop('alternatives');raw.update(mode='search',max_candidates=6,max_battles=36)
        raw['anchors']=[{**b,'lock_moves':True} for b in raw.pop('team')]
        report=benchmark_request(self.catalog,raw,candidate_budgets=[6],search_seeds=[0],max_cell_visits=72)
        self.assertEqual(report['reference_report']['battery_cells'],36)
        self.assertEqual(report['cell_visits'],72)
        self.assertTrue(report['trials'][0]['metrics']['best_lower_bound_objective_recovered'])

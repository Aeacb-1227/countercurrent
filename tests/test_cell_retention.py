"""Saved experiments retain the actual evidence behind every score."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from countercurrent.catalog import Catalog
from countercurrent.experiment_cache import ExperimentCache
from countercurrent.experiments import experiment_request
from test_experiments import request


class CellRetentionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.catalog = Catalog.pinned()

    def test_every_evaluated_cell_survives_json_export_and_cache_reuse(self):
        raw=request(); raw['own_policies']=['shield_tree_cheap','shield_tree_overfarm'];raw['seeds']=[0,1]
        with tempfile.TemporaryDirectory() as d, ExperimentCache(Path(d)/'cache.sqlite3') as cache:
            first=experiment_request(self.catalog,raw,cache=cache)
            exported=json.loads(json.dumps(first,allow_nan=False))
            self.assertEqual(sum(len(r['cells']) for r in exported['results']),first['battery_cells'])
            for row in exported['results']:
                self.assertEqual(len(row['cells']),row['total_cells'])
                self.assertEqual(sum(c['result']['status']=='resolved' for c in row['cells']),row['resolved_cells'])
                self.assertEqual(len({(c['scenario_id'],c['own_policy'],c['opponent_policy'],c['seed'],c['cmp_tie']) for c in row['cells']}),len(row['cells']))
                self.assertTrue(all(type(c['result']['events']) is list for c in row['cells']))
            with patch('countercurrent.experiments.battle_cell',side_effect=AssertionError('recomputed')):
                reused=experiment_request(self.catalog,raw,cache=cache)
            self.assertEqual(first['results'],reused['results'])
            self.assertEqual(reused['cache']['hits'],first['battery_cells'])

    def test_incomplete_cells_and_uncertainty_are_retained(self):
        raw=request();raw['max_turns']=1
        report=experiment_request(self.catalog,raw)
        self.assertTrue(all(c['result']['utility'] is None for r in report['results'] for c in r['cells']))
        self.assertTrue(all(r['battery_utility_bounds']==[0,1] for r in report['results']))

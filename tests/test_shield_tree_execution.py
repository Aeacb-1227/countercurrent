"""Request configuration and deterministic process battle-cell evaluation."""
import copy
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from countercurrent.catalog import Catalog
from countercurrent.experiments import experiment_request
from countercurrent.experiment_cache import ExperimentCache
from tests.test_experiments import request


class ShieldTreeExecutionTests(unittest.TestCase):
    def test_process_workers_match_serial_and_env(self):
        raw = request()
        raw.update(max_candidates=1, workers=1)
        catalog = Catalog.pinned()
        serial = experiment_request(catalog, raw)
        raw['workers'] = 2
        parallel = experiment_request(catalog, raw)
        self.assertEqual(serial['results'], parallel['results'])
        self.assertEqual(parallel['workers'], 2)
        del raw['workers']
        with patch.dict(os.environ, COUNTERCURRENT_WORKERS='2'):
            self.assertEqual(experiment_request(catalog, raw)['workers'], 2)
        raw['workers'] = 0
        with self.assertRaises(ValueError):
            experiment_request(catalog, raw)

    def test_parallel_progress_reports_each_cell(self):
        raw = request()
        raw.update(workers=2, max_candidates=1, max_turns=1)
        observed = []
        report = experiment_request(Catalog.pinned(), raw,
                                    progress=lambda done, total: observed.append((done, total)))
        self.assertEqual(observed, [(i, report['battery_cells']) for i in range(1, report['battery_cells']+1)])

    def test_tree_request_config_validation_and_cache_miss(self):
        raw = request()
        raw.update(max_candidates=1, workers=1, max_turns=20,
                   own_policies=['shield_tree_bank'],
                   shield_tree={'max_depth': 1, 'thrower_model': 'bait_heavy', 'epsilon': .1})
        catalog = Catalog.pinned()
        with tempfile.TemporaryDirectory() as d, ExperimentCache(Path(d)/'cells.sqlite') as cache:
            one = experiment_request(catalog, raw, cache=cache)
            self.assertEqual(one['shield_tree']['max_depth'], 1)
            again = experiment_request(catalog, raw, cache=cache)
            self.assertEqual(one['results'], again['results'])
            hits = cache.hits
            for field, value in [('max_depth', 2), ('thrower_model', 'nuke_heavy'), ('epsilon', .2)]:
                changed = copy.deepcopy(raw)
                changed['shield_tree'][field] = value
                experiment_request(catalog, changed, cache=cache)
                self.assertEqual(cache.hits, hits)
        for config in ({'max_depth': 5}, {'epsilon': float('nan')}, {'thrower_model': 'unknown'}, {'unknown': 1}):
            raw['shield_tree'] = config
            with self.assertRaises(ValueError):
                experiment_request(catalog, raw)

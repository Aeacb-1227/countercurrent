"""Keep workers busy across candidates without changing the complete battery."""
from concurrent.futures import ProcessPoolExecutor
import unittest
from unittest.mock import patch
from countercurrent.catalog import Catalog
from countercurrent.experiments import experiment_request
from tests.test_experiments import request


class TreeCandidateParallelTests(unittest.TestCase):
    def test_one_work_queue_contains_all_candidates_and_preserves_results(self):
        raw=request(); raw.update(workers=1,max_turns=1)
        catalog=Catalog.pinned()
        serial=experiment_request(catalog,raw)
        batches=[]
        class RecordingExecutor(ProcessPoolExecutor):
            def map(self, fn, iterable, **kwargs):
                tasks=list(iterable)
                batches.append(len(tasks))
                return super().map(fn,tasks,**kwargs)
        raw['workers']=2
        progress=[]
        with patch('countercurrent.experiments.ProcessPoolExecutor',RecordingExecutor):
            parallel=experiment_request(catalog,raw,progress=lambda done,total:progress.append((done,total)))
        self.assertEqual(batches,[parallel['battery_cells']])
        self.assertEqual(serial['results'],parallel['results'])
        self.assertEqual(progress,[(i,parallel['battery_cells']) for i in range(1,parallel['battery_cells']+1)])

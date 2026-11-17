"""Tree execution sensitivity preserves cells while using configured workers."""
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from countercurrent.catalog import Catalog
from countercurrent.experiment_cache import ExperimentCache
from countercurrent.experiments import experiment_request
from countercurrent.execution_sensitivity import evaluate_execution
from tests.test_experiments import request


class ExecutionTreeParallelTests(unittest.TestCase):
    def test_configured_parallel_cells_match_serial_and_keep_every_notification(self):
        raw=request(); raw.update(max_candidates=1,max_turns=1,workers=1)
        catalog=Catalog.pinned(); discovery=experiment_request(catalog,raw)
        profiles={'profiles':[{'id':'zero'},{'id':'miss','miss_charge_probability':1}], 'execution_seeds':[0,1]}
        serial=evaluate_execution(catalog,discovery,profiles)
        discovery['workers']=2
        progress=[]
        with patch('countercurrent.execution_sensitivity.ProcessPoolExecutor', wraps=ProcessPoolExecutor, create=True) as pool:
            parallel=evaluate_execution(catalog,discovery,profiles,progress=lambda d,t:progress.append((d,t)))
        self.assertEqual(pool.call_count,1)
        self.assertEqual(parallel['workers'],2)
        self.assertEqual(serial['teams_in_frozen_discovery_order'],parallel['teams_in_frozen_discovery_order'])
        self.assertEqual(progress,[(i,parallel['cell_visits_including_cache_reuse'])
                                  for i in range(1,parallel['cell_visits_including_cache_reuse']+1)])
        with tempfile.TemporaryDirectory() as directory, ExperimentCache(Path(directory)/'cells.sqlite') as cache:
            first=evaluate_execution(catalog,discovery,profiles,cache=cache)
            with patch('countercurrent.execution_sensitivity._execution_worker',side_effect=AssertionError('cache miss'),create=True):
                again=evaluate_execution(catalog,discovery,profiles,cache=cache)
            self.assertEqual(first,again)

    def test_zero_input_profiles_reuse_nominal_simulation_without_dropping_cells(self):
        from countercurrent.execution_sensitivity import battle_cell
        raw=request(); raw.update(max_candidates=1,max_turns=1,workers=1)
        catalog=Catalog.pinned(); discovery=experiment_request(catalog,raw)
        profiles={'profiles':[{'id':'zero'}],'execution_seeds':[0,1,2]}
        with patch('countercurrent.execution_sensitivity.battle_cell', wraps=battle_cell) as run:
            report=evaluate_execution(catalog,discovery,profiles)
        self.assertEqual(run.call_count,2)
        self.assertEqual(report['cell_visits_including_cache_reuse'],8)
        row=report['teams_in_frozen_discovery_order'][0]
        self.assertEqual(len(row['profiles'][0]['cells']),6)
        for cell in row['profiles'][0]['cells']:
            nominal=next(c for c in row['ideal_cells'] if c['cmp_tie']==cell['cmp_tie'])
            self.assertEqual(cell['result'],nominal['result'])

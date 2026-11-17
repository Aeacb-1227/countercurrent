"""Finite equipment/strategy search and frozen downstream replay."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from countercurrent.catalog import Catalog
from countercurrent.charge_strategy import compare_charge_strategies
from countercurrent.experiment_cache import ExperimentCache
from countercurrent.experiments import experiment_request
from countercurrent.adaptive_search import optimize_request
from countercurrent.execution_sensitivity import evaluate_execution
from countercurrent.validation import evaluate_frozen
from countercurrent.run_search import run_request

ROOT=Path(__file__).resolve().parents[1]

def request():
    raw=json.loads((ROOT/'examples/charge-strategy-hypothesis.json').read_text())
    raw.pop('schema_version');raw.pop('restricted_charged_moves');raw.pop('max_cells',None)
    raw.update(mode='review',alternatives=[],max_candidates=1,charge_strategy_mode='all_subsets',own_policies=['shield_tree_cheap'],opponent_policies=['shield_tree_cheap'],seeds=[0])
    return raw

class JointChargeSearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.catalog=Catalog.pinned()

    def test_added_move_can_be_ignored_without_hiding_fixed_policy_regression(self):
        expanded=request(); restricted=deepcopy(expanded)
        restricted['team'][0]['charged_moves']=['EARTHQUAKE']
        old=experiment_request(self.catalog,restricted)['results'][0]
        new=experiment_request(self.catalog,expanded)['results'][0]
        objective=lambda row:(row['robust_tested_policy_lower_bound'],row['battery_utility_bounds'][0])
        self.assertGreaterEqual(objective(new),objective(old))
        self.assertEqual(new['best_tested_charge_allowlists'][0],['EARTHQUAKE'])
        self.assertLess(new['full_equipment_policy_results']['shield_tree_cheap']['battery_utility_bounds'][0],new['battery_utility_bounds'][0])
        self.assertEqual(new['team'][0]['charged_moves'],['ACID_SPRAY','EARTHQUAKE'])
        self.assertEqual((len(new['strategy_results']),len(new['cells'])),(3,6))

    def test_all_masks_are_evaluated_and_complete_budget_is_enforced(self):
        raw=request();raw.update(max_turns=1)
        raw['team'][1]['charged_moves'].append('SUPER_POWER');raw['team'][2]['charged_moves'].append('DRAGON_PULSE')
        r=experiment_request(self.catalog,raw)
        self.assertEqual(r['battery_cells'],54)
        self.assertEqual(len(r['results'][0]['strategy_results']),27)
        self.assertTrue(all(s['battery_utility_bounds']==[0,1] for s in r['results'][0]['strategy_results']))
        raw['max_battles']=53
        with patch('countercurrent.experiments.battle_cell') as battle:
            with self.assertRaisesRegex(ValueError,'exceeding'):experiment_request(self.catalog,raw)
            battle.assert_not_called()

    def test_cached_strategies_and_separate_comparison_agree(self):
        raw=request(); standalone=json.loads((ROOT/'examples/charge-strategy-hypothesis.json').read_text())
        standalone.update(own_policies=raw['own_policies'],opponent_policies=raw['opponent_policies'],seeds=raw['seeds'])
        with tempfile.TemporaryDirectory() as d, ExperimentCache(Path(d)/'cells.sqlite') as cache:
            report=experiment_request(self.catalog,raw,cache=cache)
            compare=compare_charge_strategies(self.catalog,standalone,cache=cache)
            row=report['results'][0]
            best=next(s for s in compare['strategy_results'] if s['strategy_id']==compare['expanded_best_strategy_id'])
            self.assertEqual(row['battery_utility_bounds'],best['battery_utility_bounds'])
            self.assertEqual(row['best_tested_charge_allowlists'],best['allowed_charged_moves'])
            with patch('countercurrent.experiments.battle_cell',side_effect=AssertionError('recomputed')):
                again=experiment_request(self.catalog,raw,cache=cache)
            self.assertEqual(report['results'],again['results'])

    def test_holdout_and_zero_execution_keep_selected_mask_and_policy(self):
        raw=request();parent=experiment_request(self.catalog,raw)
        later={'format_id':raw['format_id'],'scenarios':deepcopy(raw['scenarios']),'opponent_policies':['shield_tree_cheap'],'seeds':[0]}
        later['scenarios'][0]['id']='later';later['scenarios'][0]['team'].reverse()
        held=evaluate_frozen(self.catalog,parent,later)
        original=parent['results'][0];row=held['results_in_frozen_discovery_order_not_test_ranked'][0]
        self.assertEqual(row['best_tested_charge_allowlists'],original['best_tested_charge_allowlists'])
        self.assertEqual(row['total_cells'],2)
        execution=evaluate_execution(self.catalog,parent,{'profiles':[{'id':'zero'}],'execution_seeds':[0]})
        practical=execution['teams_in_frozen_discovery_order'][0]
        self.assertEqual(practical['frozen_charge_allowlists'],original['best_tested_charge_allowlists'])
        self.assertEqual([c['result'] for c in practical['ideal_cells']],[c['result'] for c in practical['profiles'][0]['cells']])
        self.assertEqual(practical['ideal_utility_bounds'],original['battery_utility_bounds'])

    def test_tractable_joint_optimizer_exhausts_actual_masks_without_27x_overbudget(self):
        raw=request();raw.update(mode='search',max_candidates=6,max_battles=36)
        raw.pop('alternatives');raw['anchors']=[{**b,'lock_moves':True} for b in raw.pop('team')]
        report=optimize_request(self.catalog,{'experiment':raw,'rounds':3})
        self.assertEqual(report['battery_cells'],36)
        self.assertTrue(report['coverage']['exhaustive_in_declared_modelable_pool'])
        self.assertEqual(report['optimization']['cell_visits_including_cache_reuse'],36)

    def test_fixed_allowlists_cannot_change_equipment_or_leak_into_search(self):
        raw=request();raw.pop('charge_strategy_mode');raw['charge_allowlists']=[['EARTHQUAKE'],['ROCK_SLIDE'],['SKY_ATTACK']]
        report=experiment_request(self.catalog,raw)
        self.assertEqual(report['results'][0]['total_cells'],2)
        for change in ({'charge_allowlists':[['SURF'],['ROCK_SLIDE'],['SKY_ATTACK']]},{'charge_allowlists':[[],['ROCK_SLIDE'],['SKY_ATTACK']]},{'charge_allowlists':None},{'mode':'search'},{'charge_strategy_mode':'unknown'}):
            with self.subTest(change=change),self.assertRaises(ValueError):experiment_request(self.catalog,{**raw,**change})

    def test_versioned_adapter_retains_exact_strategy_selection(self):
        raw=request(); plain=run_request(self.catalog,raw)
        wrapped=run_request(self.catalog,{'schema_version':1,'kind':'experiment','request':raw})
        wrapped.pop('interface');self.assertEqual(wrapped,plain)

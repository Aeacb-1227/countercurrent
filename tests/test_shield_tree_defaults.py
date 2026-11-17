"""Default wiring, configuration cache isolation, capabilities and frozen use."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from countercurrent.catalog import Catalog
from countercurrent.engine_contract import capabilities
from countercurrent.experiment_cache import ExperimentCache
from countercurrent.experiments import experiment_request
from countercurrent.execution_sensitivity import evaluate_execution
from countercurrent.validation import freeze_discovery
from tests.test_experiments import request

ROOT=Path(__file__).resolve().parents[1]
OWN=['shield_tree_bank','shield_tree_cheap']
STYLES=['experienced','bait_heavy','nuke_heavy']


class ShieldTreeDefaultTests(unittest.TestCase):
    def test_omitted_defaults_and_capabilities(self):
        raw=request();raw.pop('own_policies');raw.pop('opponent_policies')
        raw.update(workers=1,max_candidates=1,max_turns=1)
        report=experiment_request(Catalog.pinned(),raw)
        self.assertEqual(set(report['results'][0]['policy_results']),set(OWN))
        self.assertEqual(report['opponent_policy_weights'],dict(zip(STYLES,[.7,.15,.15])))
        caps=capabilities(Catalog.pinned())
        self.assertEqual(caps['default_own_policies'],OWN)
        self.assertEqual(caps['default_opponent_policies'],STYLES)
        self.assertEqual(caps['shield_tree']['search_max_depth'],1)
        self.assertTrue(set(OWN+STYLES+['shield_tree_cheap','shield_tree_expensive']) <= set(caps['policy_ids']))

    def test_open_core_examples_use_defaults_and_enable_pool(self):
        for name in ('agent-open.json','agent-core.json'):
            raw=json.loads((ROOT/'examples'/name).read_text())['request']['experiment']
            self.assertEqual(raw['own_policies'],
                             ['shield_tree_lookahead'] if name == 'agent-open.json' else OWN)
            self.assertEqual(raw['opponent_policies'],STYLES)
            self.assertTrue(raw['opponent_moveset_pool']['enabled'])

    def test_standard_example_battery_fits_without_axis_truncation(self):
        from countercurrent.run_search import budget_request
        from countercurrent.experiments import parse_request_scenarios
        from countercurrent.opponent_moveset_pool import expand_scenarios
        raw = json.loads((ROOT/'examples/agent-open.json').read_text())
        native = budget_request(raw, 'standard')['request']
        from countercurrent.verified_meta import resolve_opponents
        e, _ = resolve_opponents(Catalog.pinned(), native['experiment'])
        scenarios, _ = expand_scenarios(Catalog.pinned(), parse_request_scenarios(Catalog.pinned(), e),
                                        e['opponent_moveset_pool'], preselected=True)
        rounds, limit = native['rounds'], e['max_candidates']
        targets = sorted({max(1, (limit*i + rounds-1)//rounds) for i in range(1,rounds+1)})
        cells = sum(targets)*len(scenarios)*len(e['own_policies'])*len(e['opponent_policies'])*len(e['seeds'])*2
        self.assertLessEqual(cells, e['max_battles'])

    def test_each_configuration_axis_misses_cache(self):
        raw=request();raw.update(workers=1,max_candidates=1,max_turns=1,
            opponent_policies=['shield_tree_cheap','shield_tree_expensive'])
        catalog=Catalog.pinned()
        with tempfile.TemporaryDirectory() as d, ExperimentCache(Path(d)/'cells.sqlite') as cache:
            first=experiment_request(catalog,raw,cache=cache)
            second=experiment_request(catalog,raw,cache=cache)
            self.assertEqual(first['results'],second['results'])
            hits=cache.hits
            for changes in ({'shield_tree':{'max_depth':2}},
                            {'shield_tree':{'charge_lookahead_turns':4}},
                            {'opponent_policy_weights':{'shield_tree_cheap':9,'shield_tree_expensive':1}},
                            {'opponent_moveset_pool':{'enabled':False,'niche_cutoff':.2}},
                            {'shield_error_rates':{'own':.2}}):
                changed={**raw,**changes}
                before=cache.misses
                experiment_request(catalog,changed,cache=cache)
                self.assertEqual(cache.hits,hits)
                self.assertGreater(cache.misses,before)

    def test_freeze_and_execution_preserve_config_weights_and_expansion(self):
        raw=request();raw.update(workers=1,max_candidates=1,max_turns=1,
            own_policies=OWN,opponent_policies=STYLES,
            shield_tree={'max_depth':2,'epsilon':.2,'charge_lookahead_turns':4},shield_error_rates={'own':.2},
            opponent_moveset_pool={'enabled':True})
        catalog=Catalog.pinned(); report=experiment_request(catalog,raw)
        frozen=freeze_discovery(catalog,report)
        self.assertEqual(frozen['shield_tree']['max_depth'],2)
        self.assertEqual(frozen['shield_tree']['charge_lookahead_turns'],4)
        execution=evaluate_execution(catalog,report,{'profiles':[{'id':'zero'}],'execution_seeds':[0]})
        row=execution['teams_in_frozen_discovery_order'][0]
        selected=report['results'][0]['best_tested_policy']
        cells=[c for c in report['results'][0]['cells'] if c['own_policy']==selected]
        self.assertEqual([c['result'] for c in cells],[c['result'] for c in row['ideal_cells']])
        self.assertEqual([c['weight']*len(OWN) for c in cells],[c['weight'] for c in row['ideal_cells']])
        self.assertEqual([c['result'] for c in row['ideal_cells']],
                         [c['result'] for c in row['profiles'][0]['cells']])

"""Opt-in shield tree travels through the normal experiment/cache contract."""
import copy
import os
import json
from time import perf_counter
from collections import Counter
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from countercurrent.catalog import Catalog
from countercurrent.engine_contract import capabilities
from countercurrent.experiment_cache import ExperimentCache
from countercurrent.experiments import POLICIES, experiment_request
from tests.test_experiments import request


class ShieldTreeIntegrationTests(unittest.TestCase):
    def test_named_policies_and_capabilities(self):
        self.assertEqual(POLICIES['shield_tree_bank'].shield, 'outcome_tree')
        self.assertEqual(POLICIES['shield_tree_bank'].charge, 'bank_for_coverage')
        self.assertEqual(POLICIES['shield_tree_cheap'].charge, 'cheap')
        self.assertIn('shield_tree_bank', capabilities(Catalog.pinned())['policy_ids'])

    def test_normal_experiment_records_tree_and_separates_cached_policy(self):
        raw = request()
        raw['max_candidates'] = 1
        raw['own_policies'] = ['shield_tree_bank']
        raw['max_turns'] = 100
        catalog = Catalog.pinned()
        with tempfile.TemporaryDirectory() as d, ExperimentCache(Path(d) / 'cells.sqlite') as cache:
            tree = experiment_request(catalog, raw, cache=cache)
            self.assertTrue(any('shield_tree:' in event for row in tree['results']
                                for cell in row['cells'] for event in cell['result']['events']))
            with patch('countercurrent.experiments.battle_cell', side_effect=AssertionError('recomputed')):
                reused = experiment_request(catalog, raw, cache=cache)
            self.assertEqual(tree['results'], reused['results'])
            baseline = copy.deepcopy(raw)
            baseline['own_policies'] = ['shield_tree_expensive']
            baseline_result = experiment_request(catalog, baseline, cache=cache)
            self.assertEqual(baseline_result['cache']['hits'], reused['cache']['hits'])
            self.assertGreater(baseline_result['cache']['misses'], reused['cache']['misses'])

    @unittest.skipUnless(os.environ.get('COUNTERCURRENT_SHIELD_TREE_FUZZ'), 'opt-in catalog 3v3 fuzz')
    def test_catalog_crash_fuzz(self):
        from tests.shield_tree_samples import Samples
        from research_engine.ordinary_team_battle import run_battle
        samples = Samples()
        counts, terminals, rollouts = Counter(), Counter(), Counter()
        benchmark = []
        start = int(os.environ.get('SHIELD_TREE_FUZZ_START', '0'))
        count = int(os.environ.get('SHIELD_TREE_FUZZ_COUNT', '300'))
        for index in range(start, start + count):
            with self.subTest(index=index):
                a, b, builds = samples.pair(index)
                began = perf_counter()
                result = run_battle(a, b, POLICIES['shield_tree_bank'], POLICIES['shield_tree_bank'],
                                    max_turns=360, chance_seed=index, fresh_battle=True)
                tree_seconds = perf_counter() - began
                if os.environ.get('COUNTERCURRENT_SHIELD_TREE_BENCHMARK') and index < 50:
                    began = perf_counter()
                    baseline = run_battle(a, b, POLICIES['shield_tree_cheap'],
                                          POLICIES['shield_tree_cheap'],
                                          max_turns=360, chance_seed=index, fresh_battle=True)
                    benchmark.append({'index': index, 'baseline_policy': 'shield_tree_cheap',
                                      'tree_seconds': tree_seconds,
                                      'baseline_seconds': perf_counter() - began,
                                      'tree_reason': result.reason, 'baseline_reason': baseline.reason})
                self.assertLessEqual(result.turns, 360)
                self.assertIn(result.reason, ('faint', 'turn_cap', 'event_cap'))
                counts.update(result.shield_tree['actual'])
                rollouts.update(result.shield_tree['rollout'])
                terminals[result.reason] += 1
        print('FUZZ ' + json.dumps({'start': start, 'count': count, 'actual_prompts': dict(counts),
                                    'terminal_reasons': dict(terminals), 'rollout': dict(rollouts),
                                    'benchmark': benchmark,
                                    'member_rejections': dict(samples.rejections)}, sort_keys=True), flush=True)

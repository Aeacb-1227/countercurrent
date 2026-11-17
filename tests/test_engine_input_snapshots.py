from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from countercurrent.catalog import Catalog
from countercurrent.adaptive_search import optimize_request
from countercurrent.guided_search import guided_request
from countercurrent.charge_strategy import compare_charge_strategies
from countercurrent.experiment_cache import ExperimentCache, dependencies
from countercurrent.experiments import experiment_request
from countercurrent.execution_sensitivity import evaluate_execution
from countercurrent.validation import evaluate_frozen, freeze_discovery

ROOT = Path(__file__).resolve().parents[1]


def request():
    raw = json.loads((ROOT / 'examples/review.json').read_text())
    raw.update(alternatives=[], max_candidates=1, own_policies=['shield_tree_cheap'], opponent_policies=['shield_tree_cheap'], seeds=[0])
    return raw


class EngineInputSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.catalog = Catalog.pinned()

    def test_progress_source_edits_cannot_poison_old_source_cache_cells(self):
        raw = request(); source_hash = dependencies(self.catalog)
        base = experiment_request(self.catalog, raw)
        record = self.catalog.species['quagsire']; original_hp = record['baseStats']['hp']
        def progress(done, total):
            if done == 1:
                record['baseStats']['hp'] = 500
        with tempfile.TemporaryDirectory() as directory, ExperimentCache(Path(directory) / 'cache.sqlite3') as cache:
            try:
                stable = experiment_request(self.catalog, raw, cache=cache, progress=progress)
                self.assertEqual(stable['dependencies'], source_hash)
                self.assertEqual(stable['results'], base['results'])
            finally:
                record['baseStats']['hp'] = original_hp
            reused = experiment_request(self.catalog, raw, cache=cache)
            self.assertEqual(reused['results'], base['results'])
            self.assertEqual(reused['cache']['hits'], 2)
            self.assertEqual(reused['results'][0]['resolved_cells'], 2)

    def test_request_and_returned_fingerprint_are_independent_of_caller_edits(self):
        raw = request(); original = deepcopy(raw)
        def progress(done, total):
            raw['format_id'] = 'caller-changed-during-run'
        report = experiment_request(self.catalog, raw, progress=progress)
        self.assertEqual(report['request'], original)
        self.assertEqual(report['format_id'], original['format_id'])
        raw['team'][0]['charged_moves'].clear()
        self.assertEqual(report['request'], original)
        freeze_discovery(self.catalog, report)

    def test_charge_strategy_source_and_equipment_inputs_stay_stable(self):
        raw = json.loads((ROOT / 'examples/charge-strategy-hypothesis.json').read_text())
        expected = compare_charge_strategies(self.catalog, raw)
        old = self.catalog.species['quagsire']['baseStats']['hp']
        def progress(done, total):
            if done == 1:
                self.catalog.species['quagsire']['baseStats']['hp'] = 500
                raw['team'][0]['charged_moves'].clear()
        try:
            actual = compare_charge_strategies(self.catalog, raw, progress=progress)
            self.assertEqual(actual, expected)
        finally:
            self.catalog.species['quagsire']['baseStats']['hp'] = old

    def test_execution_discovery_profiles_and_source_are_snapshotted(self):
        discovery = experiment_request(self.catalog, request())
        profiles = {'profiles': [{'id': 'zero'}], 'execution_seeds': [0]}
        expected = evaluate_execution(self.catalog, discovery, profiles)
        saved_discovery = deepcopy(discovery)
        old = self.catalog.species['quagsire']['baseStats']['hp']
        def progress(done, total):
            if done == 1:
                self.catalog.species['quagsire']['baseStats']['hp'] = 500
                discovery['results'][0]['team'][0]['charged_moves'].clear()
                profiles['profiles'][0]['miss_charge_probability'] = 1
        try:
            actual = evaluate_execution(self.catalog, discovery, profiles, progress=progress)
            self.assertEqual(actual, expected)
        finally:
            self.catalog.species['quagsire']['baseStats']['hp'] = old
        self.assertEqual(actual['teams_in_frozen_discovery_order'][0]['team'], saved_discovery['results'][0]['team'])

    def test_freeze_and_holdout_do_not_retain_parent_or_caller_request_aliases(self):
        discovery = experiment_request(self.catalog, request())
        original = deepcopy(discovery)
        frozen = freeze_discovery(self.catalog, discovery)
        discovery['results'][0]['team'][0]['charged_moves'].clear()
        self.assertEqual(frozen['teams'][0]['team'], original['results'][0]['team'])
        later = json.loads((ROOT / 'examples/holdout.json').read_text()); expected_request = deepcopy(later)
        old = self.catalog.species['quagsire']['baseStats']['hp']
        def progress(done, total):
            if done == 1:
                self.catalog.species['quagsire']['baseStats']['hp'] = 500
                original['results'][0]['team'][0]['charged_moves'].clear()
                later['format_id'] = 'caller-changed'
        try:
            held = evaluate_frozen(self.catalog, original, later, progress=progress)
        finally:
            self.catalog.species['quagsire']['baseStats']['hp'] = old
        self.assertEqual(held['holdout_request'], expected_request)
        self.assertEqual(held['results_in_frozen_discovery_order_not_test_ranked'][0]['team'], frozen['teams'][0]['team'])

    def test_execution_rejects_disk_engine_drift_before_battles(self):
        discovery = experiment_request(self.catalog, request())
        with patch('countercurrent.execution_sensitivity.engine_fingerprint', return_value='different'), \
                patch('countercurrent.execution_sensitivity.battle_cell') as run:
            with self.assertRaisesRegex(ValueError, 'restart Python'):
                evaluate_execution(self.catalog, discovery, {'profiles': [{'id': 'zero'}]})
            run.assert_not_called()

    def test_multiround_source_and_outer_payload_are_private_snapshots(self):
        raw = request(); raw.pop('alternatives'); raw['max_candidates'] = 8
        payload = {'experiment': raw, 'rounds': 2, 'beam_width': 2}
        original = deepcopy(payload); expected = optimize_request(self.catalog, payload)
        hp = self.catalog.species['quagsire']['baseStats']['hp']
        def progress(done, total):
            self.catalog.species['quagsire']['baseStats']['hp'] = 500
            payload['rounds'] = 10
        try:
            actual = optimize_request(self.catalog, payload, progress=progress)
        finally:
            self.catalog.species['quagsire']['baseStats']['hp'] = hp
        self.assertEqual(actual['results'], expected['results'])
        self.assertEqual(actual['optimization']['request'], original)
        self.assertEqual(actual['dependencies'], expected['dependencies'])

    def test_guided_generation_does_not_follow_caller_source_changes_during_cancellation_checks(self):
        payload = {'experiment': {'mode': 'search', 'format_id': 'great-hypothesis', 'max_candidates': 1,
                                 'own_policies': ['shield_tree_cheap'], 'opponent_policies': ['shield_tree_cheap'],
                                 'seeds': [0]}, 'scenario_count': 1, 'scenario_seed': 11, 'rounds': 1}
        expected = guided_request(self.catalog, payload)
        hp = self.catalog.species['quagsire']['baseStats']['hp']
        def cancelled():
            self.catalog.species['quagsire']['baseStats']['hp'] = 500
            return False
        try:
            actual = guided_request(self.catalog, payload, cancelled=cancelled)
        finally:
            self.catalog.species['quagsire']['baseStats']['hp'] = hp
        self.assertEqual(actual['results'], expected['results'])
        self.assertEqual(actual['opponent_generation'], expected['opponent_generation'])
        self.assertEqual(actual['dependencies'], expected['dependencies'])

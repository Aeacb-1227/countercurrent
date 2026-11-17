from copy import deepcopy
import unittest
from unittest.mock import patch

from countercurrent.catalog import Catalog
from countercurrent.experiments import source_pool
from countercurrent.guided_search import guided_request, guided_evaluation


class GuidedSearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()
        cls.pool = source_pool(cls.catalog, ['talonflame', 'quagsire', 'altaria', 'melmetal'])

    def payload(self, sid='talonflame'):
        return {'experiment': {'mode':'search', 'format_id':'great-hypothesis',
            'anchors':[{'species_id':sid}], 'max_candidates':2,
            'own_policies':['shield_tree_pressure'], 'opponent_policies':['shield_tree_cheap'],
            'seeds':[0], 'max_turns':1}, 'scenario_count':2, 'scenario_seed':1701, 'rounds':2}

    def run_guided(self, payload):
        with patch('countercurrent.guided_search.source_pool', return_value=self.pool):
            return guided_request(self.catalog, payload)

    def test_reproducible_battery_is_independent_of_anchor_and_search_seed(self):
        first = self.payload()
        before = deepcopy(first)
        a = self.run_guided(first)
        other = self.payload('quagsire')
        other['experiment']['search_seed'] = 77
        b = self.run_guided(other)
        self.assertEqual(first, before)
        self.assertEqual(a['request']['scenarios'], b['request']['scenarios'])
        self.assertEqual(a['opponent_generation']['generated_teams'], 2)
        self.assertFalse(a['opponent_generation']['population_representative'])
        self.assertFalse(a['eligible_for_strategic_ranking'])
        self.assertTrue(all('talonflame' in [m['species_id'] for m in row['team']] for row in a['results']))
        self.assertTrue(all(row['battery_utility_bounds'] == [0.0, 1.0] for row in a['results']))

    def test_custom_candidate_pool_does_not_constrain_opponents(self):
        payload = self.payload()
        base = self.run_guided(payload)
        payload['experiment']['candidate_species'] = ['talonflame','quagsire','altaria']
        result = self.run_guided(payload)
        self.assertEqual(base['request']['scenarios'], result['request']['scenarios'])
        self.assertTrue(all(m['species_id'] != 'melmetal' for r in result['results'] for m in r['team']))

    def test_one_pass_and_preparation_cancellation(self):
        payload = self.payload()
        payload['rounds'] = 1
        result = self.run_guided(payload)
        self.assertNotIn('optimization', result)
        with patch('countercurrent.guided_search.source_pool') as pool:
            with self.assertRaises(InterruptedError):
                guided_request(self.catalog, payload, cancelled=lambda: True)
            pool.assert_not_called()

    def test_rejects_silent_scenario_replacement_and_invalid_settings(self):
        for changes in ({'scenario_count':0}, {'rounds':False}, {'scenario_seed':-1}):
            with self.assertRaises(ValueError):
                self.run_guided({**self.payload(), **changes})
        payload = self.payload()
        payload['experiment']['scenarios'] = []
        with self.assertRaisesRegex(ValueError, 'supplies its own'):
            self.run_guided(payload)

    def test_generated_holdout_preserves_policy_order_and_rejects_discovery_reuse(self):
        discovery = self.run_guided(self.payload())
        request = {'format_id':'great-hypothesis', 'scenario_count':2, 'scenario_seed':1702,
                   'seeds':[7], 'opponent_policies':['shield_tree_cheap']}
        with patch('countercurrent.guided_search.source_pool', return_value=self.pool):
            report = guided_evaluation(self.catalog, discovery, request)
            rows = report['results_in_frozen_discovery_order_not_test_ranked']
            self.assertEqual([(r['team_id'],r['best_tested_policy']) for r in rows],
                             [(r['team_id'],r['best_tested_policy']) for r in discovery['results']])
            request['scenario_seed'] = 1701
            with self.assertRaises(ValueError):
                guided_evaluation(self.catalog, discovery, request)

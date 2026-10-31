"""Opt-in belief policies stay out of defaults and run through the shared scorer."""
import json
from pathlib import Path
import unittest

from countercurrent.catalog import Catalog
from countercurrent.experiments import POLICIES
from countercurrent.run_search import run_request

ROOT = Path(__file__).resolve().parents[1]


class BeliefActionWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def test_named_policy_is_opt_in_and_defaults_stay_unchanged(self):
        self.assertIn('belief_action_protect', POLICIES)
        self.assertIn('belief_action_preserve', POLICIES)
        for name in ('examples/agent-open.json', 'examples/agent-core.json',
                     'examples/review.json', 'examples/core-search.json'):
            text = (ROOT / name).read_text()
            self.assertNotIn('belief_action', text)
        dashboard = (ROOT / 'countercurrent/web/app.js').read_text()
        self.assertIn("['protect_cheap','bank_then_throw']", dashboard)
        self.assertNotIn('belief_action', dashboard)

    def test_shared_scorer_keeps_ranking_closed(self):
        raw = json.loads((ROOT / 'examples/review.json').read_text())
        raw.update(alternatives=[], max_candidates=1, seeds=[0],
                   own_policies=['belief_action_protect'], opponent_policies=['protect_cheap'])
        report = run_request(self.catalog, raw)
        self.assertFalse(report['eligible_for_strategic_ranking'])
        self.assertFalse(report['human_behavior_model_used'])
        self.assertEqual(report['results'][0]['best_tested_policy'], 'belief_action_protect')
        self.assertFalse(report['results'][0]['eligible_for_strategic_ranking'])
        self.assertTrue(any('belief action' in line.lower() or 'belief_action' in line
                            for line in report['limits']))


if __name__ == '__main__':
    unittest.main()

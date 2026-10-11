import json
from pathlib import Path
import unittest
from countercurrent.catalog import Catalog
from countercurrent.experiments import experiment_request
from countercurrent.validation import evaluate_frozen


class RevealedPolicyIntegrationTests(unittest.TestCase):
    def test_real_engine_battery_and_frozen_evaluation_accept_new_policies(self):
        root=Path(__file__).resolve().parents[1]
        request=json.loads((root/'examples/review.json').read_text())
        policies=['revealed_matchup_protect','revealed_matchup_preserve']
        request.update(own_policies=policies,opponent_policies=policies,seeds=[0],max_candidates=2)
        catalog=Catalog.pinned()
        report=experiment_request(catalog,request)
        self.assertEqual(report['battery_cells'],16)
        self.assertTrue(all(r['resolved_cells']==r['total_cells'] for r in report['results']))
        self.assertFalse(report['eligible_for_strategic_ranking'])
        holdout=json.loads((root/'examples/holdout.json').read_text())
        holdout.update(opponent_policies=policies,seeds=[1])
        result=evaluate_frozen(catalog,report,holdout)
        self.assertEqual([(r['team_id'],r['best_tested_policy']) for r in report['results']],
            [(r['team_id'],r['best_tested_policy']) for r in result['results_in_frozen_discovery_order_not_test_ranked']])

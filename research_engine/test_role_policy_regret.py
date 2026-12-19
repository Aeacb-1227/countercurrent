"""Frozen-split regret for one synthetic bad-lead, pivot and closer fixture."""
import unittest

from role_policy_regret import CANONICAL_ORDER, synthetic_bad_lead_pivot_closer_report
from scenario_policy_battery import policies


class RolePolicyRegretTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = synthetic_bad_lead_pivot_closer_report()

    def test_selection_is_frozen_before_the_later_split_and_regret_is_reported(self):
        report = self.report
        rows = report['rows']
        selected = report['selected']
        self.assertEqual(report['policy_count'], len(policies()))
        self.assertEqual(report['order_count'], 6)
        self.assertEqual(len(rows), 6 * len(policies()))
        self.assertTrue(report['split_frozen_before_selection'])
        self.assertFalse(report['selection_used_later_split'])
        self.assertFalse(report['eligible_for_strategic_ranking'])
        self.assertFalse(report['human_behavior_model_used'])
        discovery_best = max(row['discovery_utility'] for row in rows)
        self.assertEqual(selected['discovery_utility'], discovery_best)
        earliest = min((row for row in rows if row['discovery_utility'] == discovery_best),
                       key=lambda row: (row['order_index'], row['policy_index']))
        self.assertEqual(earliest['order_index'], selected['order_index'])
        self.assertEqual(earliest['policy_index'], selected['policy_index'])
        later_best = max(row['later_utility'] for row in rows)
        self.assertEqual(report['later_best_utility'], later_best)
        self.assertEqual(report['later_regret_vs_exhaustive_battery'],
                         later_best - selected['later_utility'])
        self.assertGreater(report['later_regret_vs_exhaustive_battery'], 0)
        self.assertEqual(selected['order'], list(CANONICAL_ORDER))
        self.assertEqual(selected['policy']['switch'], 'swap_first')
        self.assertFalse(selected['oracle'])
        self.assertEqual(selected['discovery_utility'], 1)
        self.assertEqual(selected['later_utility'], 0)
        non_oracle = [row for row in rows if not row['oracle']]
        non_oracle_selected = min(
            (row for row in non_oracle if row['discovery_utility'] == max(
                item['discovery_utility'] for item in non_oracle)),
            key=lambda row: (row['order_index'], row['policy_index']))
        self.assertEqual(report['later_regret_vs_non_oracle_battery'],
                         max(row['later_utility'] for row in non_oracle) - non_oracle_selected['later_utility'])
        belief = report['belief_policy']
        self.assertFalse(belief['included_in_selection'])
        self.assertEqual(belief['oracle_assumptions'], [])
        self.assertFalse(belief['eligible_for_strategic_ranking'])
        self.assertFalse(any(row['policy']['charge'] == 'belief_action' for row in rows))
        blocked = {item['id']: item['status'] for item in report['blocked_items']}
        self.assertEqual(blocked['issue_29_independent_mechanics_validation'], 'blocked')
        self.assertEqual(blocked['permissioned_real_gbl_logs'], 'blocked')
        self.assertEqual(blocked['human_execution_rates'], 'blocked')
        self.assertEqual(blocked['human_decision_calibration'], 'blocked')
        self.assertEqual(blocked['current_meta_teams'], 'blocked')
        self.assertFalse(report['blocked_items'][0]['eligible_for_strategic_ranking'])


if __name__ == '__main__':
    unittest.main()

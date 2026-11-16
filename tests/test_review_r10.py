from pathlib import Path
import unittest

from countercurrent.laic_field import _team_blocks
from countercurrent.laic_lead_order import BASELINE, render

ROOT = Path(__file__).resolve().parents[1]


class MetricLabelTests(unittest.TestCase):
    def test_prediction_names_damage_share_and_uncalibrated_penalty(self):
        row = {
            'id': 'fixture', 'ranking_score': 700, 'field_score': 710,
            'synergy': 0.8, 'comeback_worst_share': 0.32,
            'comeback_members': [{'name': 'Test', 'worst_damage_share': 0.32,
                                  'worst_against': 'enemy', 'worst_shields': 2}],
            'described': [], 'against': [],
        }
        text = '\n'.join(_team_blocks([row], [row], {}))
        self.assertIn('worst closer damage share 32%', text)
        self.assertIn('uncalibrated 40% damage-share target', text)
        self.assertNotIn('comeback', text.lower())

    def test_lead_order_names_wins_after_lead_faints(self):
        order = {'names': BASELINE, 'matchups': [],
                 'summary': {'average': 500, 'team_wins': 0, 'scenario_wins': 1,
                             'scenarios': 3, 'comebacks': 1}}
        text = render([], [order], BASELINE, 'No comparison.', [])
        self.assertIn('wins after the lead faints 33%', text)
        self.assertNotIn('comeback rate', text)

    def test_saved_reports_use_distinct_labels(self):
        field = (ROOT / 'docs/LAIC_2026_META_PREDICTION.md').read_text()
        lead = (ROOT / 'docs/LAIC_2026_LEAD_ORDER_TONIGHT.md').read_text()
        self.assertIn('worst closer damage share', field.lower())
        self.assertNotIn('comeback', field.lower())
        self.assertIn('wins after the lead faints', lead)
        self.assertNotIn('comeback rate', lead)

import json
from pathlib import Path
import tempfile
import unittest

from countercurrent.exhaustive_search import run_exhaustive


class ProbabilisticReportTests(unittest.TestCase):
    def test_saved_report_discloses_fractional_expected_value_stat_changes(self):
        # A real pinned form excluded by the ordinary duel generates a report
        # without any battles or exhaustive candidate search.
        cup = {
            'cup_id': 'review-report-only', 'title': 'Pinned report-only fixture',
            'league': 'great', 'cp_cap': 1500,
            'allow_shadows': False, 'allow_megas': False,
            'rules': [{'op': 'allow_species_ids', 'ids': ['mimikyu']}],
            'sources': [{'title': 'Regression fixture', 'url': 'https://example.invalid/report'}],
            'observed_format_ids': [],
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / 'cup.json'
            path.write_text(json.dumps(cup))
            meta = root / 'meta'
            meta.mkdir()
            report = run_exhaustive(path, root / 'output', workers=1, meta_dir=meta)
            self.assertEqual(report['counts']['loadouts_scored'], 0)
            expected = (
                'Chance below 100% shifts stages by chance times the printed stages. '
                'This is a fractional expected-value model, not a random proc; '
                'guaranteed effects apply in full.'
            )
            self.assertEqual(report['confidence']['probabilistic_buffs'], expected)
            saved = json.loads((root / 'output/report.json').read_text())
            self.assertEqual(saved['confidence']['probabilistic_buffs'], expected)

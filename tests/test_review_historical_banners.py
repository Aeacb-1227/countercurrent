from pathlib import Path
import unittest


class HistoricalBannerTests(unittest.TestCase):
    def test_pre_review_rankings_begin_with_required_historical_banner(self):
        root = Path(__file__).resolve().parents[1] / 'docs'
        expected = (
            '> **Produced before review fixes R4/R5/R6/R9/R10; '
            'numbers are historical and a rerun is required.**'
        )
        for name in ('LAIC_2026_META_PREDICTION.md', 'LAIC_2026_SECOND_MOVES.md',
                     'LAIC_2026_WALREIN_MOVESETS.md', 'LAIC_2026_LEAD_ORDER_TONIGHT.md'):
            with self.subTest(document=name):
                self.assertEqual((root / name).read_text().splitlines()[0], expected)

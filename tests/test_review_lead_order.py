import unittest
from pathlib import Path

from countercurrent.laic_lead_order import BASELINE, render


ROOT = Path(__file__).resolve().parent.parent


class LeadOrderReviewTests(unittest.TestCase):
    def test_r3_reports_expose_the_forced_faint_sequence_before_the_scores(self):
        order = {
            "names": BASELINE,
            "matchups": [],
            "summary": {
                "average": 500.0, "team_wins": 0, "scenario_wins": 0,
                "scenarios": 3, "comebacks": 0,
            },
        }
        reports = (
            render([], [order], BASELINE, "No comparison supplied.", []),
            (ROOT / "docs" / "LAIC_2026_LEAD_ORDER_TONIGHT.md").read_text(),
        )
        for report in reports:
            with self.subTest(report=report[:80]):
                introduction = report.split("## Six orders", 1)[0]
                self.assertTrue("forced faint sequence" in introduction,
                                "Report must identify the forced faint sequence before the scores")
                self.assertTrue("no voluntary switches, catches, or choice of replacement" in introduction,
                                "Report must expose the missing switch decisions before the scores")
                self.assertTrue("#119" in introduction,
                                "Report must link the unresolved switch-clock timing issue")
                self.assertNotIn("Each number below is a sequential 3v3", report)


if __name__ == "__main__":
    unittest.main()

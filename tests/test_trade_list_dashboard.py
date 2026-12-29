"""Dashboard trade-list view, cache and saved CSV handling."""
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from countercurrent.trade_list_dashboard import (
    build_dashboard, copy_decisions, load_scans, request_dashboard, save_scans,
)
from test_trade_list import SAMPLE_CSV


class TradeListDashboardTests(unittest.TestCase):
    def test_sample_csv_scores_all_six_formats_and_marks_keep_or_trade(self):
        with TemporaryDirectory() as tmp:
            view = build_dashboard(tmp, csv_text=SAMPLE_CSV, save=True)
            self.assertEqual(view["status"], "ready")
            self.assertEqual([row["label"] for row in view["formats"]],
                             ["GL", "GL Mega", "UL", "UL Mega", "ML", "ML Mega"])
            self.assertEqual(view["scan_count"], 14)
            decisions = {row["index"]: row for row in view["copies"]}
            self.assertEqual(decisions["3"]["decision"], "keep")
            self.assertTrue(any("GL" in reason for reason in decisions["3"]["why"]))
            self.assertEqual(decisions["7"]["decision"], "trade")
            self.assertTrue(any("outclassed" in reason.casefold() or "Outclassed" in reason
                                for reason in decisions["7"]["why"]))
            self.assertEqual(decisions["13"]["decision"], "review")
            self.assertEqual(len(view["copies"]), 14)
            self.assertTrue(any(row["formats"] == ["ultra", "ultra-mega"] for row in view["hunts"]))
            self.assertTrue(any(row["species_id"] == "feraligatr" for row in view["hunts"]))
            self.assertEqual(load_scans(tmp), SAMPLE_CSV)

    def test_cache_reuses_the_same_plan_without_changing_cli_shape(self):
        with TemporaryDirectory() as tmp:
            first = build_dashboard(tmp, csv_text=SAMPLE_CSV, save=True)
            second = build_dashboard(tmp)
            self.assertFalse(first["cached"])
            self.assertTrue(second["cached"])
            self.assertEqual(first["copies"], second["copies"])
            self.assertEqual(first["hunts"], second["hunts"])
            folder = Path(__file__).resolve().parents[1] / "examples/trade-list"
            saved = json.loads((folder / "trade-list.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["scan_count"], 14)
            self.assertIn("ultra", saved["reports"])

    def test_missing_scans_and_invalid_csv_fail_closed(self):
        with TemporaryDirectory() as tmp:
            missing = request_dashboard(tmp, None)
            self.assertEqual(missing["status"], "missing_scans")
            self.assertEqual(len(missing["formats"]), 6)
            with self.assertRaises(ValueError):
                save_scans(tmp, "not,a,pokegenie,csv\n")
            with self.assertRaises(ValueError):
                request_dashboard(tmp, {"csv": SAMPLE_CSV, "extra": True})

    def test_copy_decisions_keep_preferred_special_copies(self):
        plan = {
            "priorities": [{
                "league": "master", "species_id": "kyogre", "name": "Kyogre",
                "formats": ["master", "master-mega"], "rank": 2, "action": "max",
                "copies": [
                    {"index": "6", "source": "kyogre", "cp": 2916, "ivs": [14, 14, 14],
                     "quality": "max", "hundo": False, "shiny": True, "shadow": False,
                     "good_shiny": True, "good_shadow": False},
                    {"index": "7", "source": "kyogre", "cp": 2878, "ivs": [12, 11, 14],
                     "quality": "replaceable", "hundo": False, "shiny": False, "shadow": False,
                     "good_shiny": False, "good_shadow": False},
                ],
            }],
            "outside_master": [],
        }
        rows = {row["index"]: row for row in copy_decisions(plan)}
        self.assertEqual(rows["6"]["decision"], "keep")
        self.assertEqual(rows["7"]["decision"], "trade")
        self.assertTrue(any("scan 6" in reason for reason in rows["7"]["why"]))

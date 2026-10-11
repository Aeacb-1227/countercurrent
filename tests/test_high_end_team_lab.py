"""Stress-test a labeled, non-certified 2026 Great Mega 3v3 research battery."""
import json
from pathlib import Path
import unittest

from countercurrent.catalog import Catalog
from countercurrent.experiments import experiment_request


class HighEndGreatMegaBattery(unittest.TestCase):
    def test_compare_high_end_lineup_and_7_alternatives(self):
        request = json.loads((Path(__file__).resolve().parents[1] /
                              "examples/high-end-gl-mega-20261010.json").read_text())
        report = experiment_request(Catalog.pinned(), request)
        self.assertEqual(report["status"], "experimental_full_team_comparison")
        self.assertEqual(len(report["results"]), 8)
        self.assertEqual(report["battery_cells"], 768)
        self.assertFalse(report["eligible_for_strategic_ranking"])
        self.assertFalse(report["live_format_legality_verified"])
        print("HIGH_END_MEGA_BATTERY_BEGIN", flush=True)
        for i, row in enumerate(report["results"]):
            team = "/".join(x["species_id"] for x in row["team"])
            print(json.dumps({"rank_within_synthetic_battery": i + 1,
                              "team": team, "movesets": row["team"],
                              "best_policy": row["best_tested_policy"],
                              "robust_lower_bound": row["robust_tested_policy_lower_bound"],
                              "utility_bounds": row["battery_utility_bounds"],
                              "paired_delta_bounds": row.get("paired_delta_bounds_vs_original_same_policy"),
                              "resolved_cells": row["resolved_cells"],
                              "total_cells": row["total_cells"],
                              "unresolved_reasons": row["unresolved_reasons"],
                              "scenario_bounds": row["scenario_bounds"]},
                             sort_keys=True), flush=True)
        print("HIGH_END_MEGA_BATTERY_END", flush=True)


if __name__ == "__main__":
    unittest.main()

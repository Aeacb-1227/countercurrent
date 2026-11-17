from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from countercurrent.catalog import Catalog
from countercurrent.search_quality import benchmark_request, compare_reference, main


def request():
    raw = json.loads((Path(__file__).resolve().parents[1] / "examples/review.json").read_text())
    raw.update(mode="search", anchors=[{**b, "lock_moves": True} for b in raw.pop("team")],
               candidate_species=["quagsire", "melmetal", "altaria"],
               own_policies=["shield_tree_cheap"], opponent_policies=["shield_tree_cheap"], seeds=[0])
    return {"schema_version": 1, "kind": "optimize", "request": {"experiment": raw, "rounds": 3, "beam_width": 2}}


class SearchQualityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def test_real_exhaustive_reference_and_matched_trials_measure_actual_objective(self):
        payload = request()
        before = deepcopy(payload)
        result = benchmark_request(self.catalog, payload, candidate_budgets=[2, 6], search_seeds=[0, 1])
        self.assertEqual(payload, before)
        self.assertEqual(result["reference_team_count"], 6)
        self.assertEqual(result["cell_visits"], 48)
        self.assertEqual(result["planned_cell_visit_bound"], 48)
        reference = result["reference_report"]
        reference_ids = {row["team_id"] for row in reference["results"]}
        for trial in result["trials"]:
            with self.subTest(budget=trial["candidate_budget"], seed=trial["search_seed"]):
                metrics = trial["metrics"]
                self.assertTrue(metrics["all_reference_cells_resolved"])
                self.assertTrue(metrics["all_search_cells_resolved"])
                ids = {row["team_id"] for row in trial["report"]["results"]}
                self.assertTrue(ids <= reference_ids)
                self.assertEqual(trial["report"]["request"]["scenarios"], reference["request"]["scenarios"])
                if trial["candidate_budget"] == 6:
                    self.assertEqual(ids, reference_ids)
                    self.assertTrue(metrics["best_lower_bound_objective_recovered"])
                    self.assertEqual(metrics["optimal_objective_team_recall"], 1)
                    self.assertEqual(metrics["robust_lower_bound_regret"], 0)
        self.assertFalse(result["eligible_for_strategic_ranking"])
        self.assertFalse(result["holdout_used_for_selection"])

    def test_unresolved_reference_is_not_a_validated_outcome_optimum(self):
        payload = request()
        payload["request"]["experiment"]["max_turns"] = 1
        result = benchmark_request(self.catalog, payload, candidate_budgets=[2], search_seeds=[0])
        metrics = result["trials"][0]["metrics"]
        self.assertFalse(metrics["all_reference_cells_resolved"])
        self.assertFalse(metrics["all_search_cells_resolved"])
        self.assertTrue(metrics["best_lower_bound_objective_recovered"])
        self.assertAlmostEqual(metrics["optimal_objective_team_recall"], 2 / 6)
        self.assertTrue(any("unresolved" in line for line in result["limits"]))

    def test_complete_workload_preflight_and_large_space_refusal_run_no_battles(self):
        payload = request()
        with patch("countercurrent.experiments.battle_cell", side_effect=AssertionError("ran")):
            with self.assertRaisesRegex(ValueError, "cell visits"):
                benchmark_request(self.catalog, payload, candidate_budgets=[2, 6], search_seeds=[0, 1], max_cell_visits=47)
            payload["request"]["experiment"].pop("anchors")
            with self.assertRaisesRegex(ValueError, "space exceeds 200"):
                benchmark_request(self.catalog, payload)

    def test_metrics_reject_changed_battery_stale_dependencies_and_escaped_teams(self):
        result = benchmark_request(self.catalog, request(), candidate_budgets=[2], search_seeds=[0])
        reference, trial = result["reference_report"], result["trials"][0]["report"]
        for kind in ("dependencies", "battery", "team"):
            changed = deepcopy(trial)
            if kind == "dependencies":
                changed["dependencies"]["engine_sha256"] = "0" * 64
            elif kind == "battery":
                changed["request"]["seeds"] = [17]
            else:
                changed["results"][0]["team_id"] = "outside"
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                compare_reference(reference, changed)

    def test_controls_and_modes_are_explicit(self):
        for controls in ({"candidate_budgets": [True]}, {"search_seeds": [1, 1]}, {"max_cell_visits": 0}):
            with self.subTest(controls=controls), self.assertRaises(ValueError):
                benchmark_request(self.catalog, request(), **controls)
        payload = request()
        payload["request"]["experiment"]["mode"] = "review"
        with self.assertRaisesRegex(ValueError, "open/core"):
            benchmark_request(self.catalog, payload)
        payload = request()
        payload["kind"] = "guided"
        payload["request"]["experiment"].pop("scenarios")
        with self.assertRaisesRegex(ValueError, "explicit opponent"):
            benchmark_request(self.catalog, payload)

    def test_cli_preserves_request_controls_and_complete_report_privately(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "source.json"
            path.write_text(json.dumps(request()))
            output = Path(temp) / "benchmark"
            args = ["--request", str(path), "--output-dir", str(output), "--candidate-budgets", "2", "6",
                    "--search-seeds", "0", "--db", str(Path(temp) / "cache.sqlite3")]
            with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                self.assertEqual(main(args), 0)
                self.assertEqual(main(args), 1)
            self.assertEqual(json.loads((output / "request.json").read_text()), request())
            self.assertEqual(json.loads((output / "controls.json").read_text())["candidate_budgets"], [2, 6])
            self.assertEqual(json.loads((output / "manifest.json").read_text())["state"], "complete")
            self.assertEqual(json.loads((output / "report.json").read_text())["reference_team_count"], 6)
            self.assertIn("Aggregate regret when robustness ties", (output / "summary.md").read_text())
            self.assertEqual((output / "report.json").stat().st_mode & 0o777, 0o600)

from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from countercurrent.catalog import Catalog
from countercurrent.coverage_history import refinement_request
from countercurrent.run_search import main, run_request
from countercurrent.validation import freeze_discovery

ROOT = Path(__file__).resolve().parents[1]


def payload():
    request = json.loads((ROOT / "examples/search-quality-core.json").read_text())
    request["request"]["experiment"].update(max_candidates=12, max_battles=5000,
        own_policies=["shield_tree_cheap"], opponent_policies=["shield_tree_cheap"], seeds=[0])
    return request


class RefinementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def test_saved_finalists_survive_and_cannot_worsen_under_matched_battery(self):
        request = payload()
        before = deepcopy(request)
        prior = run_request(self.catalog, request)
        effective, metadata = refinement_request(self.catalog, request, prior)
        result = run_request(self.catalog, effective)
        self.assertEqual(request, before)
        self.assertTrue(set(metadata["seed_team_ids"]) <= {r["team_id"] for r in result["results"]})
        self.assertEqual(result["optimization"]["proposal_strategy"], "mixed")
        self.assertGreaterEqual((result["results"][0]["robust_tested_policy_lower_bound"], result["results"][0]["battery_utility_bounds"][0]),
                                tuple(metadata["parent_best_lower_bound_objective"]))
        self.assertFalse(result["optimization"]["score_based_species_or_combination_exclusions"])
        self.assertTrue(result["optimization"]["all_evaluated_candidates_retained"])
        self.assertEqual(len(result["results"]), 12)
        self.assertEqual(result["request"]["scenarios"], prior["request"]["scenarios"])
        freeze_discovery(self.catalog, result)

    def test_plain_experiment_is_adapted_without_changing_anchors_or_battery(self):
        request = payload()["request"]["experiment"]
        prior = run_request(self.catalog, request)
        effective, metadata = refinement_request(self.catalog, request, prior)
        self.assertEqual(effective["experiment"], request)
        self.assertEqual(effective["proposal_strategy"], "mixed")
        self.assertTrue(metadata["seed_team_ids"])
        result = run_request(self.catalog, effective)
        self.assertIsNone(result["original_team_id"])

    def test_stale_history_or_changed_opponent_assumptions_are_rejected(self):
        request = payload()
        prior = run_request(self.catalog, request)
        stale = deepcopy(prior)
        stale["dependencies"]["engine_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "stale"):
            refinement_request(self.catalog, request, stale)
        changed = deepcopy(request)
        changed["request"]["experiment"]["seeds"] = [7]
        with self.assertRaisesRegex(ValueError, "same declared"):
            refinement_request(self.catalog, changed, prior)

    def test_seed_teams_must_fit_actual_pool_anchors_and_IV_assumptions(self):
        request = payload()
        prior = run_request(self.catalog, request)
        effective, _ = refinement_request(self.catalog, request, prior)
        raw = effective["request"]
        changes = []
        duplicate = deepcopy(effective)
        duplicate["request"]["initial_teams"] = [raw["initial_teams"][0]] * 2
        changes.append(duplicate)
        ivs = deepcopy(effective)
        ivs["request"]["initial_teams"][0][2]["ivs"] = [0, 15, 15]
        changes.append(ivs)
        lock = deepcopy(effective)
        lock["request"]["initial_teams"][0] = list(reversed(lock["request"]["initial_teams"][0]))
        changes.append(lock)
        pool = deepcopy(effective)
        pool["request"]["experiment"]["candidate_species"] = ["quagsire", "melmetal", "dunsparce"]
        pool["request"]["initial_teams"] = [r["team"] for r in prior["results"] if any(m["species_id"] == "altaria" for m in r["team"])][:1]
        changes.append(pool)
        with patch("countercurrent.experiments.battle_cell", side_effect=AssertionError("ran")):
            for changed in changes:
                with self.subTest(changed=changed["request"]["initial_teams"]), self.assertRaises(ValueError):
                    run_request(self.catalog, changed)

    def test_cli_retains_complete_parent_and_supports_frozen_holdout(self):
        with tempfile.TemporaryDirectory() as temp:
            request = Path(temp) / "input.json"
            request.write_text(json.dumps(payload()))
            first, second = Path(temp) / "first", Path(temp) / "second"
            common = ["--request", str(request), "--db", str(Path(temp) / "cache.sqlite3")]
            with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                self.assertEqual(main([*common, "--output-dir", str(first)]), 0)
                self.assertEqual(main([*common, "--refine-report", str(first / "report.json"), "--output-dir", str(second)]), 0)
            parent = json.loads((first / "report.json").read_text())
            self.assertEqual(json.loads((second / "prior-report.json").read_text()), parent)
            refined = json.loads((second / "report.json").read_text())
            self.assertEqual(len(json.loads((second / "prior-report.json").read_text())["results"]), 12)
            self.assertTrue(refined["refinement"]["seed_team_ids"])
            self.assertIn("Saved parent finalists retained", (second / "summary.md").read_text())
            self.assertEqual(json.loads((second / "manifest.json").read_text())["state"], "complete")
            self.assertEqual(json.loads((second / "manifest.json").read_text())["batch_report_file"], None)
            holdout = json.loads((ROOT / "examples/holdout.json").read_text())
            holdout["format_id"] = refined["format_id"]
            from countercurrent.validation import evaluate_frozen
            held = evaluate_frozen(self.catalog, refined, holdout)
            self.assertFalse(held["policy_reselected_on_holdout"])

    def test_complete_small_space_and_seed_workload_are_checked_exactly(self):
        request = payload()
        request["request"]["experiment"].update(max_candidates=1)
        prior = run_request(self.catalog, request)
        effective, _ = refinement_request(self.catalog, request, prior)
        effective["request"]["initial_teams"] *= 2
        with self.assertRaises(ValueError):
            run_request(self.catalog, effective)

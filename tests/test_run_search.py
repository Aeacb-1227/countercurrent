"""Headless acceptance checks with the real pinned catalog/battle engine."""
from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from countercurrent.adaptive_search import optimize_request
from countercurrent.catalog import Catalog
from countercurrent.experiments import experiment_request, source_pool
from countercurrent.run_search import main, run_request, summarize

ROOT = Path(__file__).resolve().parents[1]


def request():
    raw = json.loads((ROOT / "examples/review.json").read_text())
    raw.update(max_candidates=2, own_policies=["protect_cheap"],
               opponent_policies=["protect_cheap"], seeds=[0])
    return raw


class SavedSearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def test_plain_request_is_identical_to_existing_engine_and_not_mutated(self):
        raw = request()
        before = deepcopy(raw)
        self.assertEqual(run_request(self.catalog, raw), experiment_request(self.catalog, raw))
        self.assertEqual(raw, before)

    def test_optimizer_request_matches_existing_optimizer(self):
        payload = {"experiment": request(), "rounds": 2, "beam_width": 1}
        self.assertEqual(run_request(self.catalog, payload), optimize_request(self.catalog, payload))

    def test_guided_anchor_uses_actual_engine_and_labels_sample(self):
        raw = request()
        raw.pop("scenarios")
        raw.pop("team")
        raw.update(mode="search", candidate_species=["quagsire", "melmetal", "altaria"],
                   anchors=[{"species_id": "quagsire"}])
        # Bound only expensive source enumeration; search and battles are real.
        pool = source_pool(self.catalog, ["quagsire", "melmetal", "altaria", "dunsparce"])
        with patch("countercurrent.guided_search.source_pool", return_value=pool):
            result = run_request(self.catalog, {"experiment": raw, "rounds": 1,
                                 "scenario_count": 1, "scenario_seed": 7})
        self.assertFalse(result["opponent_generation"]["observed_human_data"])
        self.assertTrue(all(any(m["species_id"] == "quagsire" for m in r["team"]) for r in result["results"]))
        self.assertIn("not observed live meta", summarize(self.catalog, result))

    def test_explicit_battery_cannot_silently_ignore_automatic_settings(self):
        with self.assertRaisesRegex(ValueError, "cannot accompany"):
            run_request(self.catalog, {"experiment": request(), "scenario_seed": 1})

    def test_saved_cli_workflow_and_holdout_preserve_original_request(self):
        with tempfile.TemporaryDirectory() as temp:
            request_path = Path(temp) / "input.json"
            raw = request()
            request_path.write_text(json.dumps(raw))
            output = Path(temp) / "run"
            stdout, stderr = StringIO(), StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                code = main(["--request", str(request_path), "--output-dir", str(output),
                             "--db", str(Path(temp) / "cache.sqlite3"),
                             "--holdout", str(ROOT / "examples/holdout.json"), "--top", "1"])
            self.assertEqual(code, 0, stderr.getvalue())
            self.assertEqual(json.loads((output / "request.json").read_text()), raw)
            manifest = json.loads((output / "manifest.json").read_text())
            report = json.loads((output / "report.json").read_text())
            holdout = json.loads((output / "holdout.json").read_text())
            self.assertEqual(manifest["state"], "complete")
            self.assertEqual(manifest["dependencies"], report["dependencies"])
            self.assertFalse(holdout["policy_reselected_on_holdout"])
            summary = (output / "summary.md").read_text()
            self.assertIn("Frozen-policy holdout", summary)
            self.assertIn("submitted original", summary)
            self.assertIn("Quagsire", stdout.getvalue())
            self.assertEqual((output / "report.json").stat().st_mode & 0o777, 0o600)

    def test_failed_holdout_retains_discovery_and_saved_partial_state(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "input.json"
            path.write_text(json.dumps(request()))
            bad = Path(temp) / "bad.json"
            bad.write_text(json.dumps({"format_id": "wrong", "scenarios": request()["scenarios"]}))
            output = Path(temp) / "run"
            with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                code = main(["--request", str(path), "--output-dir", str(output),
                             "--db", str(Path(temp) / "cache.sqlite3"), "--holdout", str(bad)])
            self.assertEqual(code, 1)
            self.assertTrue((output / "report.json").exists())
            self.assertEqual(json.loads((output / "manifest.json").read_text())["state"], "discovery_complete")
            self.assertFalse((output / "holdout.json").exists())

    def test_existing_output_directory_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "run"
            output.mkdir()
            marker = output / "request.json"
            marker.write_text("saved earlier")
            with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                code = main(["--request", str(ROOT / "examples/review.json"), "--output-dir", str(output)])
            self.assertEqual(code, 1)
            self.assertEqual(marker.read_text(), "saved earlier")

    def test_output_inside_repository_is_rejected_before_writing(self):
        path = ROOT / "forbidden-run-test"
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            code = main(["--request", str(ROOT / "examples/review.json"), "--output-dir", str(path)])
        self.assertEqual(code, 1)
        self.assertFalse(path.exists())

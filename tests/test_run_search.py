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
from countercurrent.behavior_range import OPPONENT_BEHAVIOR_POLICIES
from countercurrent.catalog import Catalog
from countercurrent.experiments import experiment_request, source_pool
from countercurrent.run_search import main, owned_forms_request, run_request, summarize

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

    def test_summary_reports_behavior_range_for_the_selected_frozen_strategy(self):
        raw = request()
        raw["opponent_policies"] = list(OPPONENT_BEHAVIOR_POLICIES)
        result = run_request(self.catalog, raw)
        row = result["results"][0]
        policy_bounds = row["policy_results"][row["best_tested_policy"]]["opponent_policy_bounds"]
        self.assertEqual(list(policy_bounds), raw["opponent_policies"])
        self.assertEqual(row["opponent_behavior_range"]["low"][0], row["robust_tested_policy_lower_bound"])
        self.assertEqual(row["opponent_behavior_range"]["high"][1], max(b[1] for b in policy_bounds.values()))
        summary = summarize(self.catalog, result)
        self.assertIn("Opponent behavior range (low / typical / high)", summary)
        self.assertIn("Battery utility bounds", summary)
        self.assertIn("Human frequencies are unknown.", summary)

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

    def test_roster_attachment_preserves_independent_results_and_reports_conflicts(self):
        raw=request()
        independent=run_request(self.catalog,raw)
        roster={"flags":[{"species_id":m["species_id"],"ownership_state":"owned_confirmed"}
                          for m in raw["team"]],"specimens":[{"specimen_id":"bad-moves",
                          "species_id":"quagsire","fast_move":"PECK","move_evidence":"user_confirmed"}]}
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"request.json"
            path.write_text(json.dumps(raw))
            roster_path=Path(temp)/"roster.json"
            roster_path.write_text(json.dumps(roster))
            output=Path(temp)/"run"
            with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                code=main(["--request",str(path),"--roster",str(roster_path),
                           "--output-dir",str(output),"--db",str(Path(temp)/"cache.sqlite3")])
            self.assertEqual(code,0)
            report=json.loads((output/"report.json").read_text())
            self.assertEqual(report["results"],independent["results"])
            self.assertEqual(report["run_id"],independent["run_id"])
            self.assertEqual(json.loads((output/"roster.json").read_text()),roster)
            overlay=json.loads((output/"roster-overlay.json").read_text())
            self.assertEqual(overlay["roster_diagnostics"]["conflicts"][0]["specimen_id"],"bad-moves")
            self.assertIn("all forms owned=True",(output/"summary.md").read_text())
            self.assertIn("Roster conflict",(output/"summary.md").read_text())
            self.assertEqual(json.loads((output/"manifest.json").read_text())["roster_overlay_file"],"roster-overlay.json")

    def test_output_inside_repository_is_rejected_before_writing(self):
        path = ROOT / "forbidden-run-test"
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            code = main(["--request", str(ROOT / "examples/review.json"), "--output-dir", str(path)])
        self.assertEqual(code, 1)
        self.assertFalse(path.exists())

    def test_owned_form_query_searches_pool_and_preserves_original_request(self):
        raw=request()
        raw.pop("team")
        raw.update(mode="search",max_candidates=3)
        roster={"flags":[{"species_id":sid,"ownership_state":"owned_confirmed"}
                         for sid in ["quagsire","melmetal","altaria"]],"specimens":[]}
        before=deepcopy(raw)
        effective,scope=owned_forms_request(self.catalog,raw,roster)
        self.assertEqual(raw,before)
        self.assertEqual(effective["candidate_species"],["altaria","melmetal","quagsire"])
        report=run_request(self.catalog,effective)
        self.assertEqual(len(report["results"]),3)
        self.assertTrue(all({m["species_id"] for m in row["team"]}==set(effective["candidate_species"])
                            for row in report["results"]))
        self.assertFalse(scope["global_search"])
        self.assertFalse(scope["moves_and_build_readiness_constrained"])

    def test_owned_query_intersects_declared_pool_and_keeps_unknown_ownership_unknown(self):
        raw={"mode":"search","candidate_species":["quagsire","melmetal","dunsparce"]}
        roster={"flags":[{"species_id":"quagsire","ownership_state":"owned_confirmed"},
                         {"species_id":"melmetal","ownership_state":"ownership_unknown"}],
                "specimens":[{"specimen_id":"bird","species_id":"altaria"}]}
        effective,_=owned_forms_request(self.catalog,raw,roster)
        self.assertEqual(effective["candidate_species"],["quagsire"])
        with self.assertRaisesRegex(ValueError,"ownership is not confirmed"):
            owned_forms_request(self.catalog,{"mode":"search","anchors":[{"species_id":"melmetal"}]},roster)
        with self.assertRaisesRegex(ValueError,"requires search mode"):
            owned_forms_request(self.catalog,request(),roster)

    def test_saved_owned_query_retains_input_effective_request_and_scope(self):
        raw=request()
        raw.pop("team")
        raw.update(mode="search",max_candidates=2)
        roster={"flags":[{"species_id":sid,"ownership_state":"owned_confirmed"}
                         for sid in ["quagsire","melmetal","altaria"]],"specimens":[]}
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"input.json"
            path.write_text(json.dumps(raw))
            roster_path=Path(temp)/"roster.json"
            roster_path.write_text(json.dumps(roster))
            output=Path(temp)/"run"
            with redirect_stdout(StringIO()),redirect_stderr(StringIO()):
                code=main(["--request",str(path),"--roster",str(roster_path),"--owned-forms-only",
                           "--output-dir",str(output),"--db",str(Path(temp)/"cache.sqlite3")])
            self.assertEqual(code,0)
            self.assertEqual(json.loads((output/"input-request.json").read_text()),raw)
            self.assertEqual(json.loads((output/"request.json").read_text())["candidate_species"],
                             ["altaria","melmetal","quagsire"])
            self.assertFalse(json.loads((output/"report.json").read_text())["collection_scope"]["global_search"])
            self.assertIn("Separate bounded query",(output/"summary.md").read_text())

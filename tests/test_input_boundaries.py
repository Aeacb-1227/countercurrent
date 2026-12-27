from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import patch

from countercurrent.adaptive_search import optimize_request
from countercurrent.app import Application
from countercurrent.catalog import Catalog
from countercurrent.experiments import experiment_request
from countercurrent.roster import RosterFlag, Specimen, load_roster_json, load_specimen_jsonl
from countercurrent.run_search import main
from countercurrent.search_quality import main as quality_main
from countercurrent.team_roster_overlay import roster_diagnostics

ROOT = Path(__file__).resolve().parents[1]


class InputBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()
        cls.raw = json.loads((ROOT / "examples/review.json").read_text())

    def test_malformed_mode_and_basis_types_fail_explicitly_before_battles(self):
        for value in ([], {}, None, True, 1):
            bad_mode = {**self.raw, "mode": value}
            bad_basis = deepcopy(self.raw)
            bad_basis["scenarios"][0]["basis"] = value
            with self.subTest(value=value), patch("countercurrent.experiments.battle_cell", side_effect=AssertionError("ran")):
                with self.assertRaisesRegex(ValueError, "mode must"):
                    experiment_request(self.catalog, bad_mode)
                with self.assertRaisesRegex(ValueError, "Optimization requires"):
                    optimize_request(self.catalog, {"experiment": bad_mode})
                with self.assertRaisesRegex(ValueError, "basis must"):
                    experiment_request(self.catalog, bad_basis)

    def test_roster_dictionary_cannot_be_reinterpreted_as_confirmed_move_slots(self):
        row = {"specimen_id": "a", "species_id": "melmetal", "fast_move": "THUNDER_SHOCK",
               "charged_moves": {"DOUBLE_IRON_BASH": True}, "move_evidence": "user_confirmed"}
        with self.assertRaisesRegex(ValueError, "charged_moves must be an array"):
            roster_diagnostics(self.catalog, {"flags": [], "specimens": [row]})
        with self.assertRaisesRegex(ValueError, "Invalid specimen line 1.*array"):
            load_specimen_jsonl([json.dumps(row)])

    def test_roster_and_jsonl_reject_wrong_slot_IV_and_enum_shapes_consistently(self):
        base = {"specimen_id": "a", "species_id": "melmetal"}
        for field, value in (("charged_moves", "AB"), ("charged_moves", None),
                             ("ivs", 12), ("ivs", "123"), ("move_evidence", []),
                             ("source_ref", 123)):
            row = {**base, field: value}
            with self.subTest(field=field, value=value):
                with self.assertRaises(ValueError):
                    load_roster_json(json.dumps({"flags": [], "specimens": [row]}))
                with self.assertRaises(ValueError):
                    load_specimen_jsonl([json.dumps(row)])
        for data in ({"flags": [{"species_id": "melmetal", "ownership_state": []}], "specimens": []},
                     {"flags": [], "specimens": [{**base, "extra": 1}]}):
            with self.assertRaises(ValueError):
                load_roster_json(json.dumps(data))

    def test_direct_roster_objects_validate_types_without_incidental_exceptions(self):
        with self.assertRaisesRegex(ValueError, "ownership"):
            RosterFlag("melmetal", {})
        with self.assertRaisesRegex(ValueError, "move evidence"):
            Specimen("a", "melmetal", move_evidence={})
        with self.assertRaisesRegex(ValueError, "IVs"):
            Specimen("a", "melmetal", ivs=15)
        with self.assertRaisesRegex(ValueError, "source reference"):
            Specimen("a", "melmetal", source_ref=None)

    def test_valid_unknown_and_confirmed_roster_slots_stay_unchanged(self):
        row = {"specimen_id": "a", "species_id": "melmetal", "fast_move": "THUNDER_SHOCK",
               "charged_moves": ["DOUBLE_IRON_BASH"], "move_evidence": "user_confirmed", "ivs": [0, 15, 15]}
        roster = load_roster_json(json.dumps({"flags": [], "specimens": [row]}))
        self.assertEqual(roster.specimens, load_specimen_jsonl([json.dumps(row)]))
        self.assertEqual(roster.specimens[0].ivs, (0, 15, 15))
        self.assertEqual(roster.ownership("altaria"), "ownership_unknown")
        self.assertEqual(roster.ownership("melmetal"), "owned_confirmed")
        self.assertTrue(roster_diagnostics(self.catalog, {"flags": [], "specimens": [row]})["source_compatible"])

    def test_search_and_benchmark_cli_preserve_prepared_inputs_on_cache_failure(self):
        with tempfile.TemporaryDirectory() as temp:
            for label, runner, target, source in (("search", main, "countercurrent.run_search.ExperimentCache", "review.json"),
                                                   ("quality", quality_main, "countercurrent.experiment_cache.ExperimentCache", "search-quality-core.json")):
                output = Path(temp) / label
                errors = StringIO()
                with self.subTest(label=label), patch(target, side_effect=sqlite3.DatabaseError("cache write failed")), redirect_stdout(StringIO()), redirect_stderr(errors):
                    self.assertEqual(runner(["--request", str(ROOT / "examples" / source), "--output-dir", str(output)]), 1)
                self.assertIn("Cache storage error", errors.getvalue())
                self.assertIn("fresh --db", errors.getvalue())
                self.assertEqual(json.loads((output / "manifest.json").read_text())["state"], "prepared")
                self.assertTrue((output / "request.json").exists())
                self.assertFalse((output / "report.json").exists())

    def test_async_cache_failure_returns_actionable_job_error(self):
        with tempfile.TemporaryDirectory() as temp:
            app = Application(temp, catalog=self.catalog)
            try:
                with patch("countercurrent.durable_cache.open_experiment_cache", side_effect=sqlite3.OperationalError("unable to open database file")):
                    job = app.submit(self.raw)
                    deadline = time.monotonic() + 5
                    while app.job(job["job_id"])["status"] in {"queued", "running"}:
                        self.assertLess(time.monotonic(), deadline)
                        time.sleep(.01)
                    state = app.job(job["job_id"])
                self.assertEqual(state["status"], "failed")
                self.assertIn("Cache storage error", state["error"])
                self.assertIsNone(state["result"])
            finally:
                app.close()

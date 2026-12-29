from datetime import date
import http.client
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from countercurrent.app import Application, make_server
from countercurrent.catalog import Catalog
from countercurrent.learning_report import behavior_report


TEAM = [
    {"species_id": "quagsire", "fast_move": "MUD_SHOT", "charged_moves": ["AQUA_TAIL", "STONE_EDGE"]},
    {"species_id": "melmetal", "fast_move": "THUNDER_SHOCK", "charged_moves": ["ROCK_SLIDE", "SUPER_POWER"]},
    {"species_id": "altaria", "fast_move": "DRAGON_BREATH", "charged_moves": ["SKY_ATTACK", "DRAGON_PULSE"]},
]


class LocalAppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.app = Application(cls.temp.name)
        cls.server = make_server(cls.app, 0)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.app.close()
        cls.temp.cleanup()

    def http(self, path, payload=None, *, token=True, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=10)
        hs = {"X-Countercurrent-Token": self.app.token} if token else {}
        if payload is not None:
            hs["Content-Type"] = "application/json"
        hs.update(headers or {})
        conn.request("GET" if payload is None else "POST", path,
                     body=json.dumps(payload) if payload is not None else None, headers=hs)
        response = conn.getresponse()
        body = response.read()
        info = dict(response.getheaders())
        code = response.status
        conn.close()
        return code, info, body

    def api(self, path, payload=None):
        status, _, body = self.http(path, payload)
        self.assertEqual(status, 200, body)
        return json.loads(body)

    def test_post_discovery_roster_overlay_is_session_only(self):
        request = {"format_id": "great-hypothesis", "teams": [{"team_id": "one", "team": TEAM}],
                   "roster": {"flags": [{"species_id": "quagsire", "ownership_state": "owned_confirmed"}], "specimens": []}}
        self.assertFalse(self.api("/api/roster-validate", {"roster": request["roster"]})["roster_saved"])
        report = self.api("/api/roster-overlay", request)
        self.assertFalse(report["roster_saved"])
        self.assertEqual(report["teams_in_input_order"][0]["members"][0]["ownership_state"], "owned_confirmed")
        self.assertFalse(report["teams_in_input_order"][0]["all_forms_owned"])
        status, _, _ = self.http("/api/roster-overlay", request, token=False)
        self.assertEqual(status, 403)

    def test_dashboard_assets_and_complete_catalog(self):
        for route in ("/", "/app.css", "/app.js"):
            status, headers, body = self.http(route, token=False)
            self.assertEqual(status, 200)
            self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
            self.assertNotIn(b"__SESSION_TOKEN__", body)
        missing = self.api("/api/trade-list")
        self.assertEqual(missing["status"], "missing_scans")
        self.assertEqual([row["label"] for row in missing["formats"]],
                         ["GL", "GL Mega", "UL", "UL Mega", "ML", "ML Mega"])
        showcase = self.api("/api/showcase")
        self.assertGreater(len(showcase["forms"]), 100)
        squirtle = next(row for row in showcase["forms"] if row["id"] == "squirtle")
        self.assertEqual(squirtle["mean_height_m"], 0.5)
        scored = self.api("/api/showcase-score", {
            "form_id": "squirtle",
            "copies": [{"height_m": 0.84, "weight_kg": 16.54, "iv_total": 45, "xxl": False}],
        })
        self.assertAlmostEqual(scored["copies"][0]["breakdown"]["height_points"], 768.0)
        result = self.api("/api/catalog")
        self.assertEqual(len(result["species"]), len(self.app.catalog.species))
        self.assertEqual(len(result["moves"]), len(self.app.catalog.moves))
        species = {row["id"]: row for row in result["species"]}
        self.assertEqual(species["palkia_origin"]["mega_levels"], [])
        self.assertEqual(species["metagross_mega"]["mega_levels"], [1, 2, 3])
        self.assertEqual(species["mewtwo_mega_y"]["mega_levels"], [1, 2, 3, 4])

    def test_roster_validation_reports_specimen_source_conflicts(self):
        result=self.api("/api/roster-validate", {"roster":{"flags":[],"specimens":[
            {"specimen_id":"unknown","species_id":"not-a-source-form"},
            {"specimen_id":"wrong-moves","species_id":"melmetal","fast_move":"PECK"}]}})
        self.assertEqual(result["status"],"source_conflicts")
        self.assertFalse(result["source_compatible"])
        self.assertEqual({r["specimen_id"] for r in result["conflicts"]},{"unknown","wrong-moves"})
        self.assertFalse(result["roster_saved"])

    def test_trade_list_scores_uploaded_csv_for_all_six_formats(self):
        sample = Path(__file__).with_name("test_trade_list.py")
        namespace = {}
        exec(sample.read_text(encoding="utf-8").split("def screen", 1)[0], namespace)
        report = self.api("/api/trade-list", {"csv": namespace["SAMPLE_CSV"], "save": True})
        self.assertEqual(report["status"], "ready")
        self.assertEqual([row["label"] for row in report["formats"]],
                         ["GL", "GL Mega", "UL", "UL Mega", "ML", "ML Mega"])
        self.assertTrue(any(row["decision"] == "keep" for row in report["copies"]))
        self.assertTrue(any(row["decision"] == "trade" for row in report["copies"]))
        cached = self.api("/api/trade-list")
        self.assertTrue(cached["cached"])
        self.assertEqual(cached["copies"], report["copies"])

    def test_private_routes_require_session_token_and_same_origin(self):
        for route in ("/api/catalog", "/api/showcase", "/api/trade-list", "/api/log", "/api/status", "/api/capabilities"):
            self.assertEqual(self.http(route, token=False)[0], 403)
        self.assertEqual(self.http("/api/status", headers={"Host": "attacker.example"})[0], 403)
        self.assertEqual(self.http("/api/status", headers={"Origin": "https://attacker.example"})[0], 403)

    def test_nonascii_invalid_token_returns_forbidden_without_disconnect(self):
        self.assertEqual(self.http("/api/status", headers={"X-Countercurrent-Token": "invalid-é"})[0], 403)

    def test_stale_delete_temporary_file_does_not_block_future_deletion(self):
        stale = Path(self.temp.name) / "battles.private.tmp"
        stale.write_text("interrupted old deletion")
        saved = self.api("/api/log", {"observed_date": "2026-10-10", "format_id": "deletion-test",
                        "your_team": [b["species_id"] for b in TEAM],
                        "opponents_seen": ["quagsire"], "result": "W"})
        self.api("/api/log-delete", {"battle_id": saved["battle"]["battle_id"]})
        self.assertEqual(self.api("/api/log?format_id=deletion-test")["records"], [])
        self.assertFalse(list(Path(self.temp.name).glob("battle-delete-*.tmp")))
        stale.unlink()

    def test_no_arbitrary_file_read_or_unknown_write(self):
        self.assertEqual(self.http("/../../README.md")[0], 404)
        self.assertEqual(self.http("/api/unknown", {"filename": "/etc/passwd"})[0], 400)

    def test_pressure_audit_tradeoffs_and_traits_connected(self):
        audit = self.api("/api/audit", {"format_id": "great-hypothesis", "team": TEAM, "threats": ["quagsire"]})
        self.assertFalse(audit["eligible_for_strategic_ranking"])
        trade = self.api("/api/tradeoff", {"species_id": "dunsparce",
                         "left": {"fast_move": "BITE", "charged_moves": ["DRILL_RUN", "ROCK_SLIDE"]},
                         "right": {"fast_move": "ROLLOUT", "charged_moves": ["DRILL_RUN", "ROCK_SLIDE"]}})
        self.assertIn("fast_one_turn", trade["lost_move_specific_traits_with_right"])
        self.assertEqual(trade["metric_deltas_descriptive_only"]["first_charge_turns"]["left"], 10)
        self.assertEqual(trade["metric_deltas_descriptive_only"]["first_charge_turns"]["right"], 12)
        traits = self.api("/api/traits", {"mode": "species", "species_id": "quagsire"})
        self.assertEqual(traits["results"][0]["species_id"], "quagsire")

    def test_async_experiment_end_to_end(self):
        mirror = [dict(member, ivs=[0, 15, 15]) for member in TEAM]
        result = self.api("/api/experiment", {"mode": "review", "format_id": "great-hypothesis",
                          "team": mirror, "alternatives": [], "max_candidates": 1,
                          "scenarios": [{"id": "mirror", "team": mirror, "basis": "hypothesis"}],
                          "own_policies": ["protect_cheap"], "opponent_policies": ["protect_cheap"], "seeds": [0]})
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            job = self.api("/api/jobs/" + result["job_id"])
            if job["status"] in {"complete", "failed"}:
                break
            time.sleep(.02)
        self.assertEqual(job["status"], "complete", job)
        self.assertEqual(job["result"]["results"][0]["battery_utility_bounds"], [.5, .5])
        self.assertFalse(job["result"]["eligible_for_strategic_ranking"])

    def test_guided_search_uses_async_route(self):
        from countercurrent.experiments import source_pool
        pool = source_pool(self.app.catalog, [b['species_id'] for b in TEAM])
        with patch('countercurrent.guided_search.source_pool', return_value=pool):
            submitted = self.api('/api/guided-search', {'experiment': {
                'mode':'search', 'format_id':'great-hypothesis', 'anchors':[{'species_id':'quagsire'}],
                'max_candidates':2, 'max_turns':1, 'own_policies':['protect_cheap'],
                'opponent_policies':['protect_cheap'], 'seeds':[0]}, 'scenario_count':1, 'rounds':1})
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                job = self.api('/api/jobs/' + submitted['job_id'])
                if job['status'] in {'complete','failed'}:
                    break
                time.sleep(.02)
        self.assertEqual(job['status'], 'complete', job)
        self.assertFalse(job['result']['opponent_generation']['population_representative'])
        self.assertEqual(len(job['result']['results']), 2)

    def test_bad_job_is_reported_without_crashing_server(self):
        result = self.api("/api/experiment", {"mode": "bogus"})
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            job = self.api("/api/jobs/" + result["job_id"])
            if job["status"] == "failed":
                break
            time.sleep(.02)
        self.assertEqual(job["status"], "failed")
        self.assertTrue(job["error"])
        self.assertEqual(self.http("/api/status")[0], 200)

    def test_multiround_optimizer_uses_real_async_route(self):
        submitted = self.api("/api/optimize", {"rounds": 2, "beam_width": 1,
            "experiment": {"mode": "review", "format_id": "great-hypothesis", "team": TEAM,
                "max_candidates": 2, "locked_slots": [0],
                "scenarios": [{"id": "optimizer-fiction", "team": TEAM, "basis": "hypothesis"}],
                "own_policies": ["typed_pressure_protect"], "opponent_policies": ["protect_cheap"], "seeds": [0]}})
        self.assertEqual(submitted["status"], "queued")
        job_id = submitted["job_id"]
        # Cold reference-IV searches compete for CPU with other simulations.
        # Wait for the submitted worker before checking the public job result.
        self.app.jobs[job_id]["future"].result(timeout=60)
        job = self.api("/api/jobs/" + job_id)
        self.assertEqual(job["status"], "complete", job)
        self.assertEqual(job["result"]["optimization"]["rounds_completed"], 2)
        self.assertFalse(job["result"]["eligible_for_strategic_ranking"])

    def test_journal_saves_only_seen_opponents_and_exact_moves(self):
        result = self.api("/api/log", {"observed_date": "2026-10-10", "format_id": "journal-test",
                          "your_team": [b["species_id"] for b in TEAM],
                          "your_movesets": [[b["fast_move"], *b["charged_moves"]] for b in TEAM],
                          "opponents_seen": ["quagsire"], "result": "L"})
        report = self.api("/api/log?format_id=journal-test")
        self.assertEqual(report["records"][0]["opponents_seen"], ["quagsire"])
        self.assertEqual(report["report"]["distinct_battles"], 1)
        self.assertIsNone(report["report"]["observed_team_win_share"])
        self.assertEqual((Path(self.temp.name) / "battles.private.jsonl").stat().st_mode & 0o777, 0o600)
        self.api("/api/log-delete", {"battle_id": result["battle"]["battle_id"]})
        self.assertEqual(self.api("/api/log?format_id=journal-test")["records"], [])

    def test_meta_api_keeps_only_complete_opponents_and_never_exposes_outcomes(self):
        fmt = "meta-privacy-test"
        template = {"observed_date": "2026-10-11", "format_id": fmt,
                    "your_team": ["talonflame", "azumarill", "clodsire"], "league": "great"}
        self.api("/api/log", {**template, "opponents_seen": ["quagsire"], "result": "L"})
        self.api("/api/log", {**template, "opponents_seen": ["feraligatr", "charjabug"],
                              "result": "W"})
        saved = self.api("/api/log", {**template,
                         "opponents_seen": ["clodsire", "feraligatr", "melmetal"],
                         "result": "L", "rating_before": 2040})
        visible = self.api("/api/meta-log?format_id=" + fmt)
        self.assertEqual(len(visible["records"]), 1)
        self.assertEqual(visible["summary"]["complete_opponent_teams"], 1)
        self.assertEqual(visible["records"][0]["opp_lead"], "clodsire")
        self.assertEqual(visible["records"][0]["opp_third"], "melmetal")
        self.assertFalse(any(k in str(visible).lower() for k in
                             ("rating_before", "result", "your_team", "elo_before", "2040")))
        self.assertEqual(self.api("/api/log?format_id=" + fmt)["report"]["distinct_battles"], 3)

        payload = {"source": "community-example", "battle_id": "first", "reported_date": "2026-10-11",
                   "observed_date": "", "format_id": fmt, "league": "great",
                   "source_kind": "crowdsourced", "opp_lead": "magnezone",
                   "opp_second": "cradily", "opp_third": "kingdra"}
        self.assertEqual(self.api("/api/meta-log-import", {"records": [payload]})["added"], 1)
        self.assertEqual(self.api("/api/meta-log-import", {"records": [payload]})["added"], 0)
        self.assertEqual(self.api("/api/meta-log?format_id=" + fmt)
                         ["summary"]["complete_opponent_teams"], 2)
        self.assertEqual(self.http("/api/meta-log-import",
                         {"records": [{**payload, "result": "W"}]})[0], 400)
        self.assertEqual(self.http("/api/meta-log-import",
                         {"records": [{**payload, "battle_id": "unknown", "opp_third": "?"}]})[0], 400)
        self.assertEqual(self.http("/api/meta-log?format_id=" + fmt, token=False)[0], 403)

    def test_replay_keeps_future_reveal_out_of_prior_decision(self):
        result = self.api("/api/replay", {"battle_id": "fictional", "observed_date": "2026-10-10",
                          "format_id": "great-hypothesis", "source_kind": "synthetic", "events": [
                              {"turn": 0, "kind": "opponent_reveal", "opponent_seen_index": 0, "species_id": "quagsire"},
                              {"turn": 4, "kind": "decision", "choice": "shield"},
                              {"turn": 5, "kind": "opponent_reveal", "opponent_seen_index": 1, "species_id": "melmetal"}]})
        self.assertEqual(result["decisions"][0]["known_opponent_by_first_sighting"], ["quagsire", None, None])

    def test_diagnose_log_and_flex_swap_endpoints(self):
        report = self.api("/api/diagnose-log", {
            "log": "Azumarill, Altaria, Skarmory W\nJellicent, Drapion, Azumarill L lag\n",
            "team": "Azumarill, Altaria, Skarmory", "lead": "Azumarill",
            "format": "great", "run_flex": False})
        self.assertEqual(report["status"], "battle_log_diagnostics")
        self.assertEqual(report["lag"]["losses"], 1)
        self.assertEqual(report["recommendation"]["action"], "learn")
        self.assertEqual(report["pattern_profile"]["attribution"]["losses"]["by_cause"]["lag"], 1)
        self.assertEqual(self.http("/api/diagnose-log", {"log": "W"}, token=False)[0], 403)
        html = self.http("/", token=False)[2]
        self.assertIn(b"setcheck", html)
        self.assertIn(b"Learn from this log", html)
        swapped = self.app.call("/api/flex-swap", {
            "core": ["azumarill", "altaria"], "flex": "skarmory",
            "candidates": ["skarmory", "lanturn"], "format": "great"})
        self.assertEqual(swapped["status"], "flex_swap_recommendation")
        self.assertTrue(swapped["candidates"])


class LauncherTests(unittest.TestCase):
    def test_android_launcher_finds_package_from_another_directory(self):
        import subprocess
        script = Path(__file__).resolve().parents[1] / "scripts/start-android.sh"
        with tempfile.TemporaryDirectory() as cwd:
            result = subprocess.run(["sh", str(script), "--help"], cwd=cwd,
                                    capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--open-browser", result.stdout)

    def test_android_opener_passes_url_as_an_argument(self):
        from countercurrent.app import open_dashboard
        with patch("countercurrent.app.shutil.which", return_value="/termux/termux-open-url"), \
             patch("countercurrent.app.subprocess.run") as run:
            self.assertTrue(open_dashboard("http://127.0.0.1:8765"))
            run.assert_called_once_with(["/termux/termux-open-url", "http://127.0.0.1:8765"],
                                        check=True, timeout=10)


class LearningIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def request(self):
        return {"kind": "shield", "records": [], "reviewed": True, "permission_to_analyze": True,
                "scope": {"format_id": "great-hypothesis", "league": "great", "source_kind": "firsthand",
                          "role": "opponent", "as_of": "2026-10-10"}}

    def test_empty_evidence_abstains(self):
        result = behavior_report(self.catalog, self.request())
        self.assertEqual(result["evaluation"]["status"], "insufficient_evidence")
        self.assertFalse(result["automatic_training_enabled"])

    def test_switch_report_accepts_the_dashboard_alias_and_cli_evidence_kind(self):
        raw = self.request()
        raw["records"] = [{
            "source": "fixture", "battle_id": "1", "event_id": "1", "date": "2026-10-09",
            "format_id": "great-hypothesis", "league": "great", "source_kind": "firsthand",
            "role": "opponent", "kind": "switch_timing", "actor_species": "quagsire",
            "opposing_species": "melmetal", "actor_shields": 2, "opposing_shields": 2,
            "action": "stay", "eligibility_proof": "timer_unlocked_and_bench_available",
            "evidence_ref": "fixture",
        }]
        reports = [behavior_report(self.catalog, {**raw, "kind": kind}) for kind in ("switch", "switch_timing")]
        self.assertEqual([report["selected_events"] for report in reports], [1, 1])
        self.assertEqual(reports[0]["evaluation"], reports[1]["evaluation"])

    def test_training_permission_cannot_be_a_truthy_string(self):
        raw = self.request()
        raw["permission_to_analyze"] = "true"
        with self.assertRaises(ValueError):
            behavior_report(self.catalog, raw)

    def test_reviewed_real_events_score_later_battles_not_future_labels(self):
        raw = self.request()
        raw["scope"]["as_of"] = "2026-12-01"
        raw["scope"]["max_age_days"] = 365
        from datetime import timedelta
        for i in range(50):
            raw["records"].append({"source": "explicit-test-fixture", "battle_id": str(i), "event_id": "1",
                "date": (date(2026, 10, 1) + timedelta(days=i)).isoformat(), "format_id": "great-hypothesis",
                "league": "great", "source_kind": "firsthand", "role": "opponent", "defender": "quagsire",
                "attacker": "melmetal", "shields_available": 2, "action": "shield" if i % 2 else "no_shield"})
        result = behavior_report(self.catalog, raw)
        self.assertEqual(result["selected_events"], 50)
        self.assertEqual(result["evaluation"]["status"], "evaluated_on_held_out_sample")
        self.assertFalse(result["population_calibration_verified"])

    def test_mixed_scope_is_filtered_before_scoring(self):
        raw = self.request()
        raw["records"] = [{"source": "fixture", "battle_id": "1", "event_id": "1", "date": "2026-10-09",
                "format_id": "another-format", "league": "great", "source_kind": "firsthand", "role": "opponent",
                "defender": "quagsire", "attacker": "melmetal", "shields_available": 2, "action": "shield"}]
        result = behavior_report(self.catalog, raw)
        self.assertEqual(result["input_events"], 1)
        self.assertEqual(result["selected_events"], 0)


if __name__ == "__main__":
    unittest.main()

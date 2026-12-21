"""Exercise the local tool adapters and the real loopback HTTP boundary."""

import csv
from http.client import HTTPConnection
from io import StringIO
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

from countercurrent import cli, serve, serve_panels, sync
from countercurrent.catalog import best_legal_level


ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = json.loads((ROOT / "examples/review.json").read_text())
MATCHUP = {"format": "great", "team": EXAMPLE["team"], "opponent": [
    {"species_id": "feraligatr", "fast_move": "SHADOW_CLAW", "charged_moves": ["HYDRO_CANNON", "ICE_BEAM"]},
    {"species_id": "dunsparce", "fast_move": "ROLLOUT", "charged_moves": ["DRILL_RUN", "ROCK_SLIDE"]},
    {"species_id": "whimsicott", "fast_move": "FAIRY_WIND", "charged_moves": ["SEED_BOMB", "MOONBLAST"]},
]}


class WorkspaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workspace = serve.Workspace()

    def test_real_collection_recommendations_use_saved_panel(self):
        stream = StringIO()
        writer = csv.writer(stream)
        writer.writerow(("Index", "Name", "Pokemon", "CP", "HP", "Atk IV", "Def IV", "Sta IV",
                         "Level Min", "Level Max"))
        for index, species_id in enumerate(("azumarill", "talonflame", "clodsire"), 1):
            species = self.workspace.battle_catalog.species[species_id]
            stats = best_legal_level(species, (0, 15, 15), self.workspace.cpms)
            writer.writerow((index, species["speciesName"], species["dex"], stats.cp, stats.hp,
                             0, 15, 15, stats.level, stats.level))
        report = self.workspace.recommend({
            "format": "great", "csv": stream.getvalue(),
            "battle_log": "Altaria / Melmetal / Clodsire L\n",
        })
        self.assertEqual(report["historical_panel"], "great.json")
        self.assertEqual(report["local_meta"]["used_battles"], 1)
        self.assertEqual(report["tested_orders"], 6)
        self.assertTrue(report["teams"])
        self.assertGreater(report["teams"][0]["recovery_wins"], 0)

    def test_bundled_cup_resolves_to_its_league_and_uploads_are_removed(self):
        seen = []
        def inspect(path, fmt, *, cup, log):
            self.assertEqual((fmt, cup.cup_id), ("great", "holiday"))
            self.assertEqual(path.read_text(), "collection")
            self.assertEqual(log.read_text(), "local log")
            seen.extend((path, log))
            raise ValueError("invalid collection")

        with patch.object(serve, "recommend", side_effect=inspect):
            with self.assertRaisesRegex(ValueError, "invalid collection"):
                self.workspace.recommend({"format": "holiday", "csv": "collection", "battle_log": "local log"})
        self.assertTrue(seen)
        self.assertTrue(all(not path.exists() for path in seen))
        self.assertFalse(self.workspace.recommendation_lock.locked())

    def test_recommend_rejects_paths_and_concurrent_screens(self):
        with self.assertRaisesRegex(ValueError, "supported recommendation"):
            self.workspace.recommend({"format": "../private", "csv": "data"})
        with self.workspace.recommendation_lock:
            with self.assertRaisesRegex(RuntimeError, "already running"):
                self.workspace.recommend({"format": "great", "csv": "data"})

    def test_unresolved_matchup_is_not_reported_as_a_tie(self):
        invalid_level = dict(MATCHUP["team"][0], ivs=[15, 15, 15], level=50)
        report = self.workspace.matchup(dict(MATCHUP, team=[invalid_level, *MATCHUP["team"][1:]]))
        self.assertEqual(report["result"]["status"], "unsupported")
        self.assertIsNone(report["result"]["utility"])

    def test_comparison_uses_one_cap_and_preserves_spread_order(self):
        settings = dict(species_id="venusaur", cap=34)
        spreads = [[15, 15, 15], [0, 0, 0]]
        first, second = self.workspace.compare(dict(settings, spreads=spreads))["reports"]
        self.assertIsNone(first["level_50"]["best"])
        self.assertIsNone(first["level_50"]["rank"])
        self.assertEqual(second["level_50"]["rank"],
                         self.workspace.iv(dict(settings, ivs=spreads[1]))["level_50"]["rank"])
        self.assertLessEqual(second["level_50"]["best"]["cp"], 34)

    def test_unavailable_panels_are_not_shortcuts(self):
        exists = Path.is_file
        with patch.object(Path, "is_file", lambda p: p.name != "holiday.json" and exists(p)):
            options = serve.Workspace().options()
        self.assertNotIn("holiday", options["cup_titles"])
        self.assertNotIn("holiday", options["cups"])
        self.assertIn("love", options["cup_titles"])

    def test_launcher_exposes_serve_help(self):
        proc = subprocess.run([sys.executable, "-m", "countercurrent", "serve", "--help"],
                              cwd=ROOT, capture_output=True, text=True, check=True)
        self.assertIn("countercurrent serve", proc.stdout)
        self.assertIn("--port", proc.stdout)


class ServeHTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = serve.make_server(0)
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        _, _, document = cls.call("GET", "/")
        cls.token = re.search(rb'name="countercurrent-token" content="([^"]+)"', document)[1].decode()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join()
        cls.server.server_close()

    @classmethod
    def call(cls, method, route, *, body=None, headers=None):
        conn = HTTPConnection("127.0.0.1", cls.server.server_port, timeout=30)
        try:
            conn.request(method, route, body=body, headers=headers or {})
            response = conn.getresponse()
            return response.status, dict(response.getheaders()), response.read()
        finally:
            conn.close()

    def api(self, route, payload):
        status, _, body = self.call("POST", route, body=json.dumps(payload),
                                    headers={"Content-Type": "application/json",
                                             "X-Countercurrent-Token": self.token})
        return status, json.loads(body)

    def test_compare_uses_unfloored_hp_for_cp_at_shared_level(self):
        status, result = self.api("/api/iv-compare", dict(
            species_id="pidgeot", spreads=[[0, 0, 0], [15, 15, 15]], cap=1308, level=25.5))
        self.assertEqual(status, 200)
        first, second = result["reports"]
        stats = first["specimen"]
        self.assertEqual((stats["cp"], stats["hp"]), (1309, 131))
        self.assertGreater(stats["unfloored_hp"], 131)
        self.assertEqual(int(stats["attack"] * (stats["defense"] * stats["unfloored_hp"]) ** .5 / 10), 1309)
        self.assertTrue(stats["exceeds_cp_cap"])
        self.assertEqual(first["level_50"]["best"]["level"], 25)
        self.assertEqual(second["specimen"]["level"], 25.5)
        self.assertGreater(second["specimen"]["unfloored_hp"], stats["unfloored_hp"])

    def test_compare_matches_individual_checks_including_mega_warnings(self):
        settings = dict(species_id="sableye_mega", league="great", level=50, best_buddy=True)
        spreads = [[15, 15, 15], [0, 14, 12]]
        status, pair = self.api("/api/iv-compare", dict(settings, spreads=spreads))
        self.assertEqual(status, 200)
        self.assertEqual(len(pair["reports"]), 2)
        for ivs, report in zip(spreads, pair["reports"]):
            code, single = self.api("/api/iv-check", dict(settings, ivs=ivs))
            self.assertEqual(code, 200)
            self.assertEqual("base_form_warning" in report["specimen"], ivs == spreads[0])
            for stats in (report["specimen"], report["level_50"]["best"], report["level_51"]["best"]):
                self.assertEqual(int(stats.pop("unfloored_hp")), stats["hp"])
            self.assertEqual(report, single)

    def test_compare_master_buddy_and_moves(self):
        status, result = self.api("/api/iv-compare", dict(
            species_id="venusaur", spreads=[[15, 15, 15], [0, 0, 0]], league="master",
            best_buddy=True, fast_move="VINE_WHIP"))
        self.assertEqual(status, 200)
        first, second = result["reports"]
        self.assertEqual(first["level_51"]["rank"], 1)
        self.assertEqual(first["level_51"]["best"]["cp"], 3112)
        self.assertEqual(second["level_50"]["rank"], 4096)
        self.assertEqual(second["move_access"]["requested"][0]["move_id"], "VINE_WHIP")

    def test_compare_rejects_invalid_or_ambiguous_settings(self):
        valid = dict(species_id="pidgeot", spreads=[[1, 2, 3], [4, 5, 6]], league="great")
        for payload in [None, {}, valid | {"ivs": [0, 0, 0]}, valid | {"cap": 1200},
                        valid | {"unknown": True}, valid | {"league": "holiday"},
                        *(valid | {"spreads": value} for value in
                          (None, [], [[1, 2, 3]], [[0, 0, 0]] * 3, [[0, 0, 0], [True, 1, 1]],
                           [[16, 0, 0], [1, 2, 3]]))]:
            with self.subTest(payload=payload):
                self.assertEqual(self.api("/api/iv-compare", payload)[0], 400)
        self.assertEqual(self.call("POST", "/api/iv-compare")[0], 403)

    def get_panel(self, path):
        code, headers, body = self.call("GET", path, headers={"X-Countercurrent-Token": self.token})
        self.assertEqual(code, 200)
        self.assertEqual(headers["Cache-Control"], "no-store")
        return json.loads(body)

    def test_read_only_routes_require_token_and_refuse_paths(self):
        _, _, page = self.call("GET", "/")
        for route in ("/api/review-log", "/api/sync-status"):
            self.assertIn(('data-panel="' + route.split("/")[-1] + '"').encode(), page)
            self.assertEqual(self.call("GET", route)[0], 403)
            self.assertEqual(self.call("GET", route + "?path=/tmp",
                                       headers={"X-Countercurrent-Token": self.token})[0], 404)
        self.assertEqual(self.api("/api/sync-status", {})[0], 404)
        for bad in ({"path": "private"}, {"log": []}, {"log": "{"}, {"log": ""},
                    {"log": '{"battles": 2, "reviews": []}'}):
            self.assertEqual(self.api("/api/review-log", bad)[0], 400)

    def test_recent_battles_keep_missing_dates_and_omit_private_fields(self):
        with TemporaryDirectory() as folder, patch.object(serve_panels, "LOGS", Path(folder)):
            self.assertEqual(self.get_panel("/api/review-log")["recent"], [])
            path = Path(folder) / "local.csv"
            path.write_text("battle_id,result,date_time_local,reported_date,opp_lead,video_file_ref\n"
                            "2,L,,2026-12-01,Melmetal,private\n"
                            "1,W,2026-11-02,,Altaria,private\n"
                            "3,?,,,,private\n")
            (Path(folder) / "session.csv").write_text("league,owner_team_named_order\nGreat,private\n")
            (Path(folder) / "link.csv").symlink_to(path)
            before = path.read_bytes()
            report = self.get_panel("/api/review-log")
            self.assertEqual((report["battles"], report["skipped"]), (2, 1))
            first, second = report["recent"]
            self.assertEqual(first["reported"], "2026-12-01")
            self.assertFalse(first["dates"])
            self.assertEqual(second["opponents"][0], "Altaria")
            self.assertNotIn("private", json.dumps(report))
            self.assertEqual(path.read_bytes(), before)

    def test_shorthand_and_saved_reviews_without_simulation(self):
        source = "=== Great League ===\nTeam: Altaria / Melmetal / Clodsire\n" + "W\n" * 21
        source += "L: Altaria # private\nLead: Melmetal\nT\n"
        with patch("countercurrent.review_log.Matchups.simulate", side_effect=AssertionError):
            code, report = self.api("/api/review-log", {"log": source})
            self.assertEqual(code, 200, report)
            self.assertEqual((report["wins"], report["losses"], report["ties"]), (21, 1, 1))
            self.assertEqual(len(report["recent"]), 20)
            tie, loss = report["recent"][:2]
            self.assertEqual((tie["lead"], loss["lead"]), ("Melmetal", None))
            self.assertEqual(loss["opponents"], ["Altaria", None, None])
            self.assertNotIn("private", json.dumps(report))
            saved = dict(battles=2, wins=1, losses=1, ties=0, reviews=[
                dict(opponent_team=["Melmetal", None, None], status="skipped", note="private")])
            code, report = self.api("/api/review-log", {"log": json.dumps(saved)})
            self.assertEqual(code, 200)
            self.assertTrue(report["losses_only"])
            self.assertEqual(report["recent"][0]["status"], "skipped")
            self.assertNotIn("private", json.dumps(report))

    def test_inspect_local_snapshots_without_network_or_writes(self):
        with TemporaryDirectory() as folder, patch.object(sync, "_download", side_effect=AssertionError):
            cache = Path(folder) / "cache"
            with patch.object(serve_panels, "CACHE", cache):
                self.assertEqual(self.get_panel("/api/sync-status")["snapshots"], [])
                self.assertFalse(cache.exists())
                result = cli.run(["sync", "--offline", "--input-dir", str(ROOT / "tests/fixtures/sync"),
                                  "--season", "28", "--cache-dir", str(cache)])
                self.assertTrue(result["ok"])
                path = Path(result["sources"]["gobattlelog"]["path"])
                (cache / ("gobattlelog-" + "a"*64 + ".json")).write_bytes(path.read_bytes())
                (cache / ("pokeminers-" + "b"*64 + ".json")).symlink_to(path)
                path.write_bytes(b"private")
                before = {p: (p.stat().st_mtime_ns, p.read_bytes()) for p in cache.iterdir()}
                report = self.get_panel("/api/sync-status")
                self.assertEqual(before, {p: (p.stat().st_mtime_ns, p.read_bytes()) for p in cache.iterdir()})
                rows = report["snapshots"]
                self.assertEqual(len(rows), 5)
                self.assertEqual([r["source"] for r in rows if r["status"] == "invalid"],
                                 ["gobattlelog", "gobattlelog"])
                party = next(r for r in rows if r["source"] == "pokeshiori")
                self.assertEqual(party["season"], 28)
                self.assertEqual(party["sha256"], result["sources"]["pokeshiori"]["sha256"])
                for secret in ("private", folder, "origin_sha256", "species_ids"):
                    self.assertNotIn(secret, json.dumps(report))

    def test_page_assets_and_catalog(self):
        status, headers, html = self.call("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertIn(b"3v3 matchup", html)
        for route, media in (("/serve.js", "text/javascript"), ("/serve.css", "text/css")):
            code, headers, content = self.call("GET", route)
            self.assertEqual(code, 200)
            self.assertTrue(headers["Content-Type"].startswith(media))
            self.assertTrue(content)
        code, _, body = self.call("GET", "/api/options", headers={"X-Countercurrent-Token": self.token})
        self.assertEqual(code, 200)
        options = json.loads(body)
        self.assertEqual(set(options["cup_titles"]), set(options["cups"]) | {"little"})
        self.assertIn("Holiday Cup", options["cup_titles"]["holiday"])
        self.assertTrue({"great", "ultra", "master"} <= set(options["recommend_formats"]))
        self.assertIn("master-mega", options["formats"])
        self.assertIn("lickitung", {pokemon["id"] for pokemon in options["species"]})
        self.assertEqual(self.call("GET", "/../README.md")[0], 404)

    def test_host_origin_and_token_boundaries(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")
        self.assertEqual(self.call("GET", "/", headers={"Host": "external.test"})[0], 403)
        self.assertEqual(self.call("GET", "/api/options")[0], 403)
        valid = {"X-Countercurrent-Token": self.token}
        self.assertEqual(self.call("GET", "/api/options", headers=valid | {"Origin": "https://external.test"})[0],
                         403)

    def test_json_transport_errors(self):
        auth = {"X-Countercurrent-Token": self.token}
        headers = auth | {"Content-Type": "application/json"}
        for route, body, sent, expected in (
            ("/api/missing", "{}", headers, 404),
            ("/api/iv-check", "{}", auth, 415),
            ("/api/iv-check", "{", headers, 400),
            ("/api/iv-check", '{"level": NaN}', headers, 400),
            ("/api/iv-check", "[]", headers, 400),
            ("/api/iv-check", "", headers | {"Content-Length": str(serve.MAX_BODY + 1)}, 413),
        ):
            with self.subTest(route=route, body=body):
                self.assertEqual(self.call("POST", route, body=body, headers=sent)[0], expected)

    def test_iv_check_uses_unrounded_stamina_and_reports_buddy_rank(self):
        code, report = self.api("/api/iv-check", {"species_id": "pidgeot", "ivs": [0, 0, 0],
                                                  "cap": 1308, "level": 25.5, "fast_move": "GUST"})
        self.assertEqual(code, 200, report)
        self.assertEqual((report["specimen"]["cp"], report["specimen"]["hp"]), (1309, 131))
        self.assertTrue(report["specimen"]["exceeds_cp_cap"])
        self.assertEqual(report["level_50"]["best"]["level"], 25)
        self.assertTrue(report["move_access"]["requested"][0]["elite_tm_required"])
        code, buddy = self.api("/api/iv-check", {"species_id": "lickitung", "ivs": [7, 15, 15],
                                                "league": "great", "best_buddy": True})
        self.assertEqual(code, 200, buddy)
        self.assertEqual((buddy["level_50"]["rank"], buddy["level_51"]["rank"]), (2, 1))

    def test_iv_invalid_inputs(self):
        valid = {"species_id": "pidgeot", "ivs": [0, 0, 0]}
        for invalid in ({"level": True}, {"ivs": [0, 0, 16]}, {"cap": None}, {"best_buddy": "yes"},
                        {"cap": 1500, "league": "great"}, {"fast_move": "BRAVE_BIRD"}):
            with self.subTest(invalid=invalid):
                self.assertEqual(self.api("/api/iv-check", valid | invalid)[0], 400)

    def test_matchup_returns_real_battle_and_rejects_duplicate_species(self):
        code, report = self.api("/api/matchup", MATCHUP)
        self.assertEqual(code, 200, report)
        result = report["result"]
        self.assertEqual(result["status"], "resolved")
        self.assertGreater(result["turns"], 0)
        self.assertTrue(result["events"])
        self.assertEqual([len(result["remaining_hp"][side]) for side in ("a", "b")], [3, 3])
        self.assertEqual([m["species_id"] for m in report["team"]], [m["species_id"] for m in MATCHUP["team"]])
        code, message = self.api("/api/matchup", dict(MATCHUP, team=[MATCHUP["team"][0]] * 3))
        self.assertEqual(code, 400)
        self.assertIn("Duplicate", message["error"])

    def test_recommend_route_validates_upload_then_calls_workspace(self):
        with patch.object(serve.Workspace, "recommend", return_value={"teams": []}) as run:
            payload = {"format": "great", "csv": "collection"}
            code, report = self.api("/api/recommend", payload)
        self.assertEqual((code, report), (200, {"teams": []}))
        run.assert_called_once_with(payload)
        code, report = self.api("/api/recommend", {"format": "great", "csv": "bad data"})
        self.assertEqual(code, 400, report)

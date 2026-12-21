"""Offline round trips through a real serve process and the shipped CLIs."""

from contextlib import closing
import csv
from http.client import HTTPConnection
from importlib.util import find_spec
import json
import os
from pathlib import Path
from queue import Empty, Queue
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from countercurrent import box
from countercurrent.catalog import Catalog, best_legal_level, load_reference_cpm
from test_offline_quickstart import GUARD, ROOT


SERVER = "import socket\n" + GUARD.split("sys.argv = sys.argv[1:]")[0].replace(
    '    if event.startswith("socket."):',
    '''    if event == "socket.__new__" and args[1] == socket.AF_INET and args[2] == socket.SOCK_STREAM:
        return
    if event == "socket.bind" and args[1] == ("127.0.0.1", 0):
        return
    if event.startswith("socket."):''',
) + '''
from countercurrent.serve import make_server
with make_server(0) as server:
    print(server.server_port, flush=True)
    server.serve_forever()
'''
LOG = """=== Great League ===
Team: Altaria / Azumarill / Skarmory
Lead: Altaria
L: Altaria / Melmetal / Clodsire
W: Altaria / Melmetal / Clodsire
"""
RECORD_KEYS = ("battles", "wins", "losses", "ties")
BUILD_KEYS = {"species_id", "fast_move", "charged_moves", "ivs", "level", "mega_level"}


def builds(rows):
    return [{key: value for key, value in row.items() if key in BUILD_KEYS} for row in rows]


class OfflineServeIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.scratch = Path(self.enterContext(TemporaryDirectory()))
        self.env = dict(os.environ, PYTHONPATH=str(ROOT))
        self.log = self.scratch / "battles.txt"
        self.log.write_text(LOG, encoding="utf-8")
        self.port = None

    def cli(self, module, *args):
        result = subprocess.run([sys.executable, "-c", GUARD, module, *map(str, args)],
                                cwd=self.scratch, env=self.env, capture_output=True, text=True,
                                timeout=45)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def start_server(self):
        process = subprocess.Popen([sys.executable, "-c", SERVER], cwd=self.scratch, env=self.env,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

        def stop():
            if process.poll() is None:
                process.terminate()
            try:
                process.communicate(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.communicate()

        self.addCleanup(stop)
        ready = Queue()
        Thread(target=lambda: ready.put(process.stdout.readline().strip()), daemon=True).start()
        try:
            port = ready.get(timeout=15)
        except Empty:
            self.fail("Serve did not announce its loopback port")
        if not port.isdecimal():
            self.fail(process.stderr.read())
        self.port = int(port)
        self.token = re.search(r'name="countercurrent-token" content="([^"]+)"', self.http("/"))[1]

    def http(self, route, payload=None):
        with closing(HTTPConnection("127.0.0.1", self.port, timeout=45)) as conn:
            headers = {} if route == "/" else {"X-Countercurrent-Token": self.token}
            if payload is None:
                conn.request("GET", route, headers=headers)
            else:
                headers["Content-Type"] = "application/json"
                conn.request("POST", route, body=json.dumps(payload), headers=headers)
            response = conn.getresponse()
            body = response.read().decode()
        self.assertEqual(response.status, 200, body)
        return body if route == "/" else json.loads(body)

    def collection(self, league, species):
        path = self.scratch / f"{league}.csv"
        catalog = Catalog.pinned(season=box.SEASON)
        cpms = load_reference_cpm()
        with path.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(("Index", "Name", "Pokemon", "CP", "HP", "Atk IV", "Def IV", "Sta IV",
                             "Level Min", "Level Max"))
            for index, species_id in enumerate(species, 1):
                record = catalog.species[species_id]
                stats = best_legal_level(record, (0, 15, 15), cpms,
                                         cp_cap=500 if league == "little" else 1500)
                writer.writerow((index, record["speciesName"], record["dex"], stats.cp, stats.hp,
                                 0, 15, 15, stats.level, stats.level))
        return path

    def battle_summary(self):
        return self.cli("countercurrent.battle_log", self.log)

    def iv_check(self, species="pidgeot"):
        return self.http("/api/iv-check", {"species_id": species, "ivs": [0, 0, 0],
                                           "cap": 1308, "level": 25.5})

    def test_iv_command_matches_http_and_saved_log_feeds_markdown_digest(self):
        self.start_server()
        report = json.loads(self.cli("countercurrent", "iv-check", "pidgeot", "--ivs", "0/0/0",
                                     "--cap", 1308, "--level", 25.5))
        self.assertEqual(self.iv_check(), report)
        self.assertEqual((report["specimen"]["cp"], report["specimen"]["hp"]), (1309, 131))
        summary = self.scratch / "battle-summary.json"
        summary.write_text(self.battle_summary(), encoding="utf-8")
        digest = self.cli("countercurrent.report_summary", "--battle-summary", summary)
        self.assertIn("**2 battles** · 1–1–0 W–L–T", digest)
        self.assertIn("| altaria | 2 |", digest)

    def test_cli_and_serve_recommend_same_team_then_serve_simulates_it(self):
        self.start_server()
        scans = self.collection("great", ("azumarill", "talonflame", "clodsire"))
        payload = {"format": "great", "csv": scans.read_text(), "battle_log": LOG}
        report = self.http("/api/recommend", payload)
        cli = self.cli("countercurrent.recommend", "--league", "great", "--input", scans,
                       "--battle-log", self.log)
        self.assertEqual(report, json.loads(cli))
        self.assertEqual(report["local_meta"]["used_battles"], json.loads(self.battle_summary())["battles"])
        team, = report["teams"]
        request = {"format": "great", "team": builds(team["team"]),
                   "opponent": builds(team["team"])}
        match = self.http("/api/matchup", request)
        self.assertEqual(match["team"], request["team"])
        self.assertEqual(match["result"]["status"], "resolved")
        self.assertTrue(match["result"]["events"])
        self.assertEqual(self.http("/api/matchup", request), match)

    def test_little_preset_ignores_same_named_local_file_in_cli_and_serve(self):
        (self.scratch / "little").write_text("Unrelated local file", encoding="utf-8")
        self.start_server()
        scans = self.collection("little", ("bronzor", "wynaut", "vulpix"))
        cli = self.cli("countercurrent.recommend", "--league", "little", "--input", scans)
        report = self.http("/api/recommend", {"format": "little", "csv": scans.read_text()})
        self.assertEqual(report, json.loads(cli))
        self.assertEqual(report["cup"], "little")
        self.assertGreater(report["tested_orders"], 0)

    @unittest.skipUnless(find_spec("countercurrent.review_log"), "Review log is pending in PR #227")
    def test_review_log_builds_feed_serve_matchup(self):
        self.start_server()
        review = json.loads(self.cli("countercurrent", "review-log", self.log, "--json"))
        self.assertEqual(tuple(review[key] for key in RECORD_KEYS), (2, 1, 1, 0))
        loss, = review["reviews"]
        simulation = loss["simulation"]
        scenario, = simulation["scenarios"]
        own = {row["species_id"]: row for row in simulation["own_builds"]}
        request = {"format": "great", "team": builds([own[sid] for sid in scenario["order"]]),
                   "opponent": builds(simulation["opponent_builds"])}
        match = self.http("/api/matchup", request)
        self.assertEqual([row["species_id"] for row in match["team"]], scenario["order"])
        self.assertEqual(match["result"]["status"], "resolved")
        self.assertTrue(match["result"]["events"])

    @unittest.skipUnless(find_spec("countercurrent.sync"), "Validated offline sync is pending in PR #228")
    def test_sync_local_import_leaves_pinned_serve_reports_identical(self):
        self.start_server()
        before = self.iv_check("dewgong")
        options = self.http("/api/options")
        args = ("sync", "--offline", "--source", "pokeminers", "--input-dir",
                ROOT / "tests/fixtures/sync", "--cache-dir", self.scratch / "sync-cache")
        first = json.loads(self.cli("countercurrent", *args))
        self.assertTrue(first["ok"])
        entry = first["sources"]["pokeminers"]
        self.assertEqual(entry["status"], "updated")
        cache = Path(entry["path"])
        self.assertTrue(cache.is_relative_to(self.scratch / "sync-cache"))
        saved = cache.read_bytes()
        self.assertEqual(json.loads(self.cli("countercurrent", *args)), first)
        self.assertEqual(cache.read_bytes(), saved)
        # Restart so this checks a newly loaded pin rather than the old process's catalog.
        self.start_server()
        self.assertEqual(self.iv_check("dewgong"), before)
        self.assertEqual(self.http("/api/options"), options)

    def test_json_digest_matches_markdown_inputs_and_serve_log_coverage(self):
        if "--json" not in self.cli("countercurrent.report_summary", "--help"):
            self.skipTest("JSON season digest is pending in PR #224")
        self.start_server()
        scans = self.collection("great", ("azumarill", "talonflame", "clodsire"))
        recommendation = self.http("/api/recommend", {"format": "great", "csv": scans.read_text(),
                                                      "battle_log": LOG})
        summary = self.scratch / "battle-summary.json"
        summary.write_text(self.battle_summary(), encoding="utf-8")
        args = ("--battle-summary", summary)
        raw = self.cli("countercurrent.cli", "report-summary", "--json", *args)
        self.assertEqual(raw, self.cli("countercurrent.report_summary", "--format", "json", *args))
        digest = json.loads(raw)
        self.assertEqual(digest["schema_version"], 1)
        season = digest["season"]
        self.assertEqual(tuple(season[key] for key in RECORD_KEYS), (2, 1, 1, 0))
        self.assertEqual(season["battles"], recommendation["local_meta"]["used_battles"])

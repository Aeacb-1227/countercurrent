"""End-to-end refresh and fallback without network access."""
import gzip
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from countercurrent import cli, sync
from countercurrent.sync_sources import normalize, validate


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests/fixtures/sync"
HISTORY = (FIXTURES / "gobattlelog.json").read_bytes()
USAGE = (FIXTURES / "usage-stats.json").read_bytes()
RECORDS = "https://vps.gobattlelog.com/records/read.php?key=secret&path=great/latest.json.gz"
DESCRIPTOR = json.dumps({"status": "success", "records": RECORDS}).encode()


class SyncTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cache = Path(tmp.name) / "snapshots"
        guard = patch.object(sync, "_download", side_effect=AssertionError("network"))
        self.download = guard.start()
        self.addCleanup(guard.stop)

    def refresh(self, *args):
        return cli.run(["sync", "--cache-dir", str(self.cache), *map(str, args)])

    def test_offline_import_is_deterministic_and_does_not_publish_raw_fields(self):
        args = ("--offline", "--input-dir", FIXTURES, "--season", 28)
        result = self.refresh(*args)
        self.assertTrue(result["ok"])
        self.assertEqual(set(result["sources"]), set(sync.SOURCES))
        files = {p: p.read_bytes() for p in self.cache.iterdir()}
        self.assertEqual(len(files), 4)
        self.assertNotIn(b"canary", b"".join(files.values()))
        for name, info in result["sources"].items():
            self.assertEqual(info["status"], "updated")
            doc = json.loads(files[Path(info["path"])])
            self.assertEqual((doc["schema_version"], doc["source"]), (1, name))
            self.assertEqual(doc.pop("sha256"), info["sha256"])
            body = json.dumps(doc, sort_keys=True, separators=(",", ":")) + "\n"
            self.assertEqual(sha256(body.encode()).hexdigest(), info["sha256"])
        self.assertEqual(result, self.refresh(*args))
        self.assertEqual(files, {p: p.read_bytes() for p in self.cache.iterdir()})
        # An imported fixture must never stand in for a live feed.
        self.assertFalse(self.refresh("--offline")["ok"])
        self.download.assert_not_called()

    def test_native_two_step_history_then_network_failure_and_offline(self):
        args = ("--source", "gobattlelog")
        self.download.side_effect = [DESCRIPTOR, gzip.compress(HISTORY), TimeoutError(RECORDS)]
        first = self.refresh(*args)["sources"]["gobattlelog"]
        self.assertEqual(first["status"], "updated")
        self.assertEqual([c.args[0] for c in self.download.call_args_list],
                         ["https://gobattlelog.com/league_history?league=great", RECORDS])
        path = Path(first["path"])
        before = path.read_bytes()
        for extra in ([], ["--offline"]):
            report = self.refresh(*args, *extra)
            self.assertTrue(report["ok"])
            self.assertEqual(report["sources"]["gobattlelog"]["status"], "cached")
            self.assertNotIn("secret", json.dumps(report))
            self.assertEqual(path.read_bytes(), before)
        self.assertEqual(self.download.call_count, 3)
        self.assertNotIn(b"secret", before)
        self.assertFalse(self.refresh(*args, "--offline", "--league", "master")["ok"])

    def test_rejects_unexpected_history_destinations_before_second_fetch(self):
        for old, new in ((b"https:", b"http:"), (b".com/", b".com.example/"),
                         (b"/records/", b"/account/"), (b"great/", b"master/"),
                         (b"key=", b"key=other&key="), (b"success", b"error")):
            with self.subTest(new=new):
                self.download.side_effect = [DESCRIPTOR.replace(old, new)]
                result = self.refresh("--source", "gobattlelog")
                self.assertFalse(result["ok"])
                self.assertNotIn("secret", json.dumps(result))

    def test_one_bad_feed_does_not_block_another_or_replace_good_data(self):
        args = ("--source", "pokeshiori", "--season", 28, "--source", "tournament")
        html = (FIXTURES / "pokeshiori.html").read_bytes()
        group = (FIXTURES / "tournament.json").read_bytes()
        self.download.side_effect = [html, TimeoutError(), b"<html>blocked", group, html,
                                     group.replace(b"STEEL_WING", b"METAL_CLAW")]
        result = self.refresh(*args)
        self.assertFalse(result["ok"])
        shiori = result["sources"]["pokeshiori"]
        self.assertEqual(shiori["status"], "updated")
        self.assertEqual(result["sources"]["tournament"]["status"], "missing")
        retry = self.refresh(*args)
        self.assertTrue(retry["ok"])
        self.assertEqual(retry["sources"]["pokeshiori"]["status"], "cached")
        self.assertEqual(retry["sources"]["pokeshiori"]["sha256"], shiori["sha256"])
        updated = self.refresh(*args)
        self.assertNotEqual(retry["sources"]["tournament"]["sha256"],
                            updated["sources"]["tournament"]["sha256"])
        self.assertFalse(self.refresh("--season", 29, "--source", "pokeshiori", "--offline")["ok"])

    def test_atomic_failure_leaves_only_previous_snapshot(self):
        args = ("--source", "tournament")
        group = (FIXTURES / "tournament.json").read_bytes()
        self.download.side_effect = [group, group.replace(b"STEEL_WING", b"METAL_CLAW")]
        info = self.refresh(*args)["sources"]["tournament"]
        path = Path(info["path"])
        before = path.read_bytes()
        with patch.object(sync.os, "replace", side_effect=OSError("disk full")):
            cached = self.refresh(*args)["sources"]["tournament"]
        self.assertEqual(cached["status"], "cached")
        self.assertEqual(cached["reason"], "snapshot write failed")
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(list(self.cache.iterdir()), [path])

    def test_offline_refuses_corruption_wrong_scope_and_even_rehashed_invalid_data(self):
        args = ("--source", "tournament")
        self.download.side_effect = [(FIXTURES / "tournament.json").read_bytes()]
        path = Path(self.refresh(*args)["sources"]["tournament"]["path"])
        good = path.read_bytes()
        doc = json.loads(good)
        wrong = sync._snapshot("tournament", {"provider": "other"}, doc["data"])
        invalid = sync._snapshot("tournament", doc["scope"], {"movesets": []})
        for raw in (b"{", good.replace(b"SKY_ATTACK", b"FLY"), good.replace(b'version":1', b'version":2'),
                    sync._encode(wrong), sync._encode(invalid)):
            path.write_bytes(raw)
            self.assertFalse(self.refresh(*args, "--offline")["ok"])
            self.assertEqual(path.read_bytes(), raw)

    def test_event_exports_separate_from_curated_group_and_other_events(self):
        url = "https://example.org/stats.json?token=secret"
        args = ("--source", "tournament", "--tournament-url", url)
        self.download.side_effect = [USAGE]
        info = self.refresh(*args, "--event", "example-cup")["sources"]["tournament"]
        self.assertEqual(self.download.call_args.args[0], url)
        doc = json.loads(Path(info["path"]).read_bytes())
        self.assertEqual(doc["data"]["usage"][0], {"pokemon": "Azumarill", "count": 2, "usageRate": 0.5})
        self.assertNotIn("secret", str(doc) + str(info))
        self.assertFalse(self.refresh(*args, "--event", "other", "--offline")["ok"])
        self.assertFalse(self.refresh("--source", "tournament", "--offline")["ok"])
        folder = self.cache.parent / "event"
        folder.mkdir()
        shutil.copyfile(FIXTURES / "usage-stats.json", folder / "tournament.json")
        local = self.refresh("--source", "tournament", "--input-dir", folder,
                             "--event", "example-cup", "--offline")
        self.assertTrue(local["ok"])

    def test_copied_cache_cannot_impersonate_another_event_origin(self):
        args = ("--source", "tournament", "--event", "cup", "--tournament-url")
        self.download.side_effect = [USAGE]
        first = self.refresh(*args, "https://example.org/one")["sources"]["tournament"]
        other = (*args, "https://example.org/two", "--offline")
        target = self.refresh(*other)["sources"]["tournament"]["path"]
        shutil.copyfile(first["path"], target)
        self.assertFalse(self.refresh(*other)["ok"])

    def test_public_master_requires_full_size_even_on_cache_read(self):
        args = ("--source", "pokeminers", "--offline")
        info = self.refresh(*args)["sources"]["pokeminers"]
        data = normalize("pokeminers", (FIXTURES / "pokeminers.json").read_bytes(), {})
        doc = sync._snapshot("pokeminers", info["scope"], data)
        self.cache.mkdir()
        Path(info["path"]).write_bytes(sync._encode(doc))
        self.assertFalse(self.refresh(*args)["ok"])

    def test_tournament_schema(self):
        group = (FIXTURES / "tournament.json").read_bytes()
        for raw, scope in [(group.replace(before, after), {}) for before, after in (
            (b"SKY_ATTACK", b"BRAVE_BIRD"), (b"azumarill", b"skarmory_shadow"),
            (b"26.5", b"26.4"), (b"15", b"true"))] + [
            (USAGE.replace(before, after), {"event": "cup"}) for before, after in (
                (b"0.75", b"75"), (b"3", b"true"), (b"Skarmory", b"Azumarill"))]:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                validate("tournament", normalize("tournament", raw, scope), scope)

    def test_argument_validation_precedes_any_io(self):
        for args in (["--source", "pokeshiori"], ["--season", "0"], ["--event", "cup"],
                     ["--tournament-url", "https://example.org"],
                     ["--event", "cup", "--tournament-url", ""],
                     ["--event", "cup", "--tournament-url", "https://example.org:99999/"],
                     ["--event", "cup", "--tournament-url", "http://example.org"],
                     ["--event", "cup", "--tournament-url", "https://user:pass@example.org"]):
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.refresh(*args)
        self.assertFalse(self.cache.exists())

    def test_bad_compression_limits_and_tiny_public_dump(self):
        with self.assertRaises(ValueError):
            sync._read(BytesIO(b"12345"), 4)
        self.download.side_effect = [DESCRIPTOR, gzip.compress(HISTORY)[:-1],
                                     (FIXTURES / "pokeminers.json").read_bytes()]
        result = self.refresh("--source", "gobattlelog", "--source", "pokeminers")
        self.assertTrue(all(i["status"] == "missing" for i in result["sources"].values()))
        self.assertFalse(self.cache.exists())

    def test_cli_exit_status_and_both_entry_points(self):
        for prefix, extra, code in (([sys.executable, "-m", "countercurrent"], [], 1),
                                    ([str(ROOT / "bin/countercurrent")], ["--input-dir", str(FIXTURES)], 0)):
            result = subprocess.run([*prefix, "sync", "--offline", "--cache-dir", str(self.cache),
                                     "--season", "28", *extra], cwd=ROOT, text=True, capture_output=True)
            self.assertEqual(result.returncode, code, result.stderr)
            self.assertEqual(json.loads(result.stdout)["ok"], code == 0)

class TransportTests(unittest.TestCase):
    def test_timeout_redirect_policy_and_response_completeness(self):
        with patch.object(sync, "build_opener") as build:
            opener = build.return_value
            response = opener.open.return_value.__enter__.return_value
            response.read.return_value = b"{}"
            response.status = 200
            response.getheader.return_value = "2"
            self.assertEqual(sync._download(sync.CHAMPIONSHIP, 10), b"{}")
            self.assertIsNone(build.call_args.args[0].redirect_request())
            self.assertEqual(opener.open.call_args.kwargs["timeout"], 30)
            response.getheader.return_value = "4"
            with self.assertRaises(ValueError):
                sync._download(sync.CHAMPIONSHIP, 10)
            response.status = 206
            response.getheader.return_value = "2"
            with self.assertRaises(ValueError):
                sync._download(sync.CHAMPIONSHIP, 10)

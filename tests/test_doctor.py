"""Self-check reports, failure propagation, and offline CLI smoke."""

from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from countercurrent import doctor
from research_engine import source_fact_chain


class DoctorTests(unittest.TestCase):
    def test_cli_json_includes_real_offline_checks_and_both_hashes(self):
        proc = subprocess.run([sys.executable, "-m", "countercurrent", "doctor", "--json"],
                              cwd=doctor.ROOT, capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(report["schema_version"], 1)
        self.assertTrue(report["ok"])
        checks = {row["name"]: row for row in report["checks"]}
        self.assertEqual(set(checks), {"game_master", "public_counterplay", "public_rollout_switch",
                                      "serve_offline", "season_digest_offline", "unfloored_hp_cp",
                                      "smoke_timing"})
        self.assertTrue(all(row["ok"] for row in checks.values()))
        self.assertEqual(checks["public_counterplay"]["details"]["sha256"],
                         "b38cf8ca304043442094f08d93dff37d7e4c02702c87f0e0581f80ad8d551d1f")
        self.assertEqual(checks["public_rollout_switch"]["details"]["sha256"],
                         "9a92c2fb30b5aeb1c75552437afda1778c942e8aed1392d66e9c185c0e79cdca")
        self.assertEqual(checks["unfloored_hp_cp"]["details"]["cp"], 1309)
        self.assertEqual(checks["unfloored_hp_cp"]["details"]["battle_hp"], 131)
        self.assertGreater(checks["season_digest_offline"]["details"]["battles"], 0)

    def test_failures_only_prints_only_failed_checks_and_final_status(self):
        report = {"schema_version": 1, "ok": False, "checks": [
            {"name": "game_master", "ok": True, "seconds": 0.1, "details": {"species": 1753}},
            {"name": "serve_offline", "ok": False, "seconds": 0.2, "error": "Serve timed out"},
            {"name": "season_digest_offline", "ok": False, "seconds": 0.3, "error": "Missing digest"},
        ]}
        failures = [
            "FAIL serve_offline (0.200s) — Serve timed out",
            "FAIL season_digest_offline (0.300s) — Missing digest",
            "One or more checks failed.",
        ]
        with patch.object(doctor, "checkup", return_value=report):
            with redirect_stdout(StringIO()) as output:
                self.assertEqual(doctor.main(["--failures-only"]), 1)
            self.assertEqual(output.getvalue().splitlines(), failures)
            with redirect_stdout(StringIO()) as output:
                self.assertEqual(doctor.main([]), 1)
            self.assertEqual(output.getvalue().splitlines(), [
                "Countercurrent doctor", "PASS game_master (0.100s) — species=1753", *failures,
            ])
            for args in (["--json"], ["--json", "--failures-only"]):
                with self.subTest(args=args), redirect_stdout(StringIO()) as output:
                    self.assertEqual(doctor.main(args), 1)
                    self.assertEqual(output.getvalue(), json.dumps(report, indent=2) + "\n")

    def test_failures_only_success_prints_only_the_final_status(self):
        proc = subprocess.run([sys.executable, "-m", "countercurrent", "doctor", "--failures-only"],
                              cwd=doctor.ROOT, capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(proc.stdout, "All checks passed.\n")

    def test_game_master_and_multiplier_tampering_fail(self):
        with TemporaryDirectory() as directory:
            corrupt = Path(directory) / "tampered.json"
            corrupt.write_bytes(b"{}")
            for source, name in (("GAMMASTER_PATH", "Game Master"), ("CPM_PATH", "CP multiplier")):
                with self.subTest(source=source), patch.object(source_fact_chain, source, corrupt):
                    with self.assertRaisesRegex(ValueError, name + " SHA-256"):
                        doctor.game_master()

    def test_protected_report_tampering_fails(self):
        with TemporaryDirectory() as directory:
            path = Path(directory)
            (path / "public_counterplay.scored-report.json").write_text("{}")
            with patch.object(doctor, "BASELINES", path):
                with self.assertRaisesRegex(ValueError, "public_counterplay scored report SHA-256"):
                    doctor.protected_report("public_counterplay")

    def test_replay_hash_uses_canonical_report_without_engine_fingerprint(self):
        report = {"status": "ranked", "dependencies": {"engine_sha256": "current",
                                                       "catalog_sha256": "catalog"}}
        canonical = b'{"dependencies":{"catalog_sha256":"catalog"},"status":"ranked"}\n'
        expected = sha256(canonical).hexdigest()

        def replay(code, *args, timeout):
            self.assertIn("guard_network", code)
            self.assertEqual(args[args.index("--own-policy") + 1], "public_counterplay")
            self.assertEqual(args[args.index("--workers") + 1], "1")
            output = Path(args[args.index("--out-dir") + 1])
            output.mkdir()
            (output / "report.json").write_text(json.dumps(report, indent=2))

        with patch.object(doctor, "child", side_effect=replay), \
                patch.dict(doctor.PROTECTED, public_counterplay=expected):
            self.assertEqual(doctor.replay_protected("public_counterplay"),
                             {"sha256": expected, "mode": "engine_replay"})

    def test_smoke_failures_are_reported_in_text_and_checkup_continues(self):
        def smoke(code, timeout):
            if "serve_smoke" in code:
                raise subprocess.TimeoutExpired("serve", timeout)
            return '{"baselines": 2, "battles": 3}'

        with patch.object(doctor, "child", side_effect=smoke), redirect_stdout(StringIO()) as output:
            self.assertEqual(doctor.main([]), 1)
        self.assertIn("FAIL serve_offline", output.getvalue())
        self.assertIn("PASS season_digest_offline", output.getvalue())
        self.assertIn("FAIL smoke_timing", output.getvalue())

    def test_floored_cp_and_slow_smoke_fail_independently(self):
        floored = {"specimen": {"cp": 1306}}

        def smoke(code, timeout):
            return json.dumps(floored if "serve_smoke" in code else {"battles": 6})

        with patch.object(doctor, "child", side_effect=smoke), patch.object(doctor, "SMOKE_BUDGET_SECONDS", 0):
            report = doctor.checkup()
        checks = {row["name"]: row for row in report["checks"]}
        self.assertFalse(report["ok"])
        self.assertIn("expected 1309, got 1306", checks["unfloored_hp_cp"]["error"])
        self.assertFalse(checks["smoke_timing"]["ok"])

    def test_guard_blocks_outbound_dns_connections_and_processes(self):
        with self.assertRaises(SystemExit):
            doctor.guard_network("socket.getaddrinfo", ("example.test", 443))
        with self.assertRaises(SystemExit):
            doctor.guard_network("socket.connect", (None, ("127.0.0.1", 8124)), loopback=8123)
        with self.assertRaises(SystemExit):
            doctor.guard_network("subprocess.Popen", ())
        doctor.guard_network("socket.__new__", (None, socket.AF_INET, socket.SOCK_STREAM), loopback=0)
        doctor.guard_network("socket.bind", (None, ("127.0.0.1", 0)), loopback=0)
        doctor.guard_network("socket.connect", (None, ("127.0.0.1", 8123)), loopback=8123)

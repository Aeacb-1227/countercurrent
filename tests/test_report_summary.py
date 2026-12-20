"""Integration checks for the offline digest and its saved-report boundary."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from countercurrent import report_summary as digest


class ReportSummaryTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.baseline = digest._read(digest.BASELINES / "great.json")
        self.battles = digest._read(digest.BATTLES)
        self.trades = digest._read(digest.TRADES)

    def cli(self, *args):
        with redirect_stdout(StringIO()) as output:
            digest.main(list(map(str, args)))
        return output.getvalue()

    def error(self, *args):
        with redirect_stderr(StringIO()) as error, redirect_stdout(StringIO()) as out:
            with self.assertRaises(SystemExit) as exit_code:
                digest.main(list(map(str, args)))
        self.assertEqual(exit_code.exception.code, 2)
        self.assertEqual(out.getvalue(), "")
        self.assertNotIn("Traceback", error.getvalue())
        return error.getvalue()

    def render(self, **kwargs):
        return digest.markdown([self.baseline], self.battles, self.trades, **kwargs)

    def save(self, name, value):
        path = self.root / name
        path.write_text(json.dumps(value), encoding="utf-8-sig")
        return path

    def test_default_saved_path_is_offline_and_engine_free_in_fresh_process(self):
        code = """
import runpy, sys
def reject(event, args):
    if event in ('socket.connect', 'sqlite3.connect', 'subprocess.Popen'):
        raise AssertionError(event)
sys.addaudithook(reject)
sys.argv = ['report_summary']
runpy.run_module('countercurrent.report_summary', run_name='__main__')
blocked = {'sqlite3', 'countercurrent.box', 'countercurrent.catalog', 'countercurrent.battle_log',
           'countercurrent.experiments', 'countercurrent.experiment_cache', 'countercurrent.trade_list'}
assert not blocked.intersection(sys.modules)
assert not any(name.startswith('research_engine') for name in sys.modules)
"""
        actual = subprocess.check_output([sys.executable, "-B", "-c", code],
                                         cwd=digest.EXAMPLES.parent).decode()
        self.assertEqual(actual, self.cli())
        for label in ("GL", "GL Mega", "UL", "UL Mega", "ML", "ML Mega", "Holiday Cup (GL)"):
            self.assertIn(f"| {label} |", actual)
        self.assertIn("Fictional battle-log example", actual)
        self.assertIn("Fictional Poké Genie scans", actual)
        self.assertTrue(actual.endswith("\n"))

    def test_all_registered_formats_match_box_status(self):
        self.assertEqual(digest.FORMATS.keys(), digest.box_query.FORMATS.keys())
        text = self.cli()
        for item in digest.box_query.inventory():
            if item["mode"] == "box":
                lineup = " → ".join(item["team"])
                self.assertIn(f"| {lineup} | {item['score']:.2%} |", text)
        self.battles["meta_export"] = {"format": "ultra-mega"}
        self.assertIn("Observed opponents · UL Mega", self.render())

    def test_custom_cup_uses_its_identity_and_deterministic_order(self):
        cup = self.save("one.json", dict(self.baseline, cup="spring-festival"))
        ordinary = self.save("two.json", self.baseline)
        args = ("--baseline", ordinary, "--baseline", cup)
        result = self.cli(*args)
        self.assertEqual(result, self.cli("--baseline", cup, "--baseline", ordinary))
        self.assertEqual(result, self.cli("--baselines-dir", self.root))
        self.assertLess(result.index("| GL |"), result.index("Spring Festival Cup (GL)"))
        self.assertNotIn("Holiday Cup", result)
        self.assertIn("Duplicate", self.error(*args, "--baseline", ordinary))

    def test_weighted_ties_and_legacy_shortlist_without_adverse_starts(self):
        del self.baseline["order_index"]
        self.baseline.update(weight=4, baseline_orders=12, baseline=self.baseline["baseline"][:1])
        self.baseline["baseline"][0].update(wins=2, ties=1, losses=1, score=.625,
                                             recovery_wins=0, lead_losses=0, recovery_rate=None)
        view = self.render()
        self.assertIn("62.50% | — | 1/12", view)
        ids = [build["species_id"] for build in self.baseline["baseline"][0]["team"]]
        self.assertIn(" → ".join(ids), view)

    def test_index_key_order_cannot_promote_a_losing_team(self):
        original = self.render()
        index = self.baseline["order_index"]
        lowest = list(index)[-1]
        self.baseline["order_index"] = {lowest: index[lowest], **index}
        self.assertEqual(self.render(), original)

    def test_empty_directory_bad_index_and_meta_pool_rejected(self):
        self.assertIn("No saved", self.error("--baselines-dir", self.root))
        path = self.save("invalid.json", dict(self.baseline, order_index={}))
        self.assertIn("index", self.error("--baseline", path))
        self.assertIn("baseline", self.error("--baseline", digest.EXAMPLES / "box/meta/great.json"))

    def test_opponent_counts_ties_partial_information_and_no_private_fields(self):
        self.battles.update(sample=False, meta_export={"format": "great"}, sets=[{"notes": ["secret"]}],
                            own_teams=[{"team": ["secret"]}], unresolved_opponent_names=["private | name"])
        self.battles["opponent_species"].append(dict(species="private | name", battles=5))
        self.battles["opponent_leads"].reverse()
        result = self.render(top=1)
        self.assertIn("Observed opponents · GL", result)
        self.assertIn("3–2–1 W–L–T · 50.0% wins · 2 incomplete", result)
        self.assertIn("azumarill | 4 | 66.7% | 2–1–1 | 50.0%", result)
        self.assertIn("altaria | 3 | 50.0% | 2–1–0 | 66.7%", result)
        for fragment in ("private", "secret", "Fictional battle", "jellicent |"):
            self.assertNotIn(fragment, result)

    def test_empty_battle_and_hunt_reports(self):
        self.battles.update(battles=0, wins=0, losses=0, ties=0, incomplete_opponent_battles=0,
                            opponent_species=[], opponent_leads=[], win_rate=None)
        self.trades.update(priorities=[], sample=False)
        result = self.render()
        self.assertIn("No battles recorded", result)
        self.assertIn("No open hunts", result)
        self.assertNotIn("Power-up candidates", result)

    def test_explicit_text_input_uses_log_parser_without_export_or_simulation(self):
        from countercurrent import battle_log
        log = self.root / "shorthand.txt"
        log.write_text("Altaria, ?, Altaria W # private note\nL: ? / Azumarill / ?\n-2345\n",
                       encoding="utf-8-sig")
        with patch.object(battle_log, "export_meta", side_effect=AssertionError), \
                patch.object(battle_log.box, "battle_cell", side_effect=AssertionError):
            view = self.cli("--battle-log", log)
        self.assertIn("2 incomplete lineups", view)
        self.assertIn("altaria | 1 | 50.0%", view)
        self.assertNotIn("private note", view)
        self.assertNotIn("2345", view)
        self.assertNotIn("Fictional battle", view)

    def test_bundled_battle_summary_matches_the_analyzer(self):
        log = self.root / "example.txt"
        log.write_text("Altaria / Azumarill / Skarmory W\n"
                       "Shadow Dragonair / Charjabug / ? L\n"
                       "Jellicent / Drapion / Azumarill T\n"
                       "Altaria / Skarmory / Azumarill L\n"
                       "Jellicent / ? / ? W\n"
                       "Altaria / Azumarill / Skarmory W\n")
        summary = json.loads(json.dumps(digest._from_log(log)))
        self.assertEqual(dict(summary, sample=True), self.battles)
        self.assertIn("--battle-summary", self.error("--battle-log", digest.BATTLES))

    def test_trade_components_exceptions_and_aggregate_only(self):
        self.trades.update(sample=False)
        for row in self.trades["priorities"]:
            for copy in row["copies"]:
                copy["index"] = "private-scan-" + copy["index"]
        result = self.render(top=3)
        self.assertIn("melmetal or meltan", result)
        self.assertIn("zacian_crowned_sword | ML, ML Mega | Find | zacian_hero", result)
        self.assertIn("GL +45.7 pp", result)
        self.assertIn("kyogre / kyogre_primal", result)
        self.assertNotIn("private-scan", result)
        self.assertNotIn("15/15/15", result)
        self.assertNotIn("Fictional Poké", result)
        self.assertNotIn("| 4 | jellicent", result)

    def test_missing_baseline_differs_from_zero_and_no_trade_is_invented(self):
        first = self.trades["priorities"][0]
        first.update(trade_for=[], direct_remote_trade=False)
        first["upgrades"][0]["gain_pp"] = None
        first["upgrades"][1]["gain_pp"] = 0
        result = self.render(top=1)
        self.assertIn("Hunt / special access | GL first team, GL Mega unchanged", result)
        self.assertNotIn("melmetal or meltan", result)

    def test_saved_summary_and_trade_overrides_are_read_only(self):
        paths = [self.save("stats.json", dict(self.battles, sample=False)),
                 self.save("hunts.json", dict(self.trades, sample=False))]
        before = [p.read_bytes() for p in paths]
        args = ("--battle-summary", paths[0], "--trade-list", paths[1])
        text = self.cli(*args)
        self.assertNotIn("Fictional", text)
        self.assertNotIn(str(self.root), text)
        target = self.root / "digest.md"
        self.assertEqual(self.cli(*args, "-o", target), "")
        self.assertEqual(target.read_text(), text)
        self.assertEqual(target.stat().st_mode & 0o077, 0)
        for path in (*paths, target):
            self.error(*args, "--output", path)
        self.assertEqual(before, [p.read_bytes() for p in paths])
        self.assertEqual(target.read_text(), text)

    def test_invalid_files_do_not_create_partial_output(self):
        out = self.root / "out.md"
        bad = self.root / "broken.json"
        bad.write_text("{")
        panel = self.save("panel.json", {"format": "great", "teams": []})
        self.assertIn("--meta-out", self.error("--battle-summary", panel, "-o", out))
        for args in (("--top", "0"), ("--baseline", bad), ("--trade-list", panel),
                     ("--battle-summary", self.root / "missing.json"),
                     ("--battle-log", bad, "--battle-summary", panel)):
            with self.subTest(args=args):
                self.error(*args, "-o", out)
                self.assertFalse(out.exists())

    def test_corrupt_counts_unsupported_trade_schema_and_markdown_injection(self):
        for key, value in (("wins", 40), ("ties", True), ("incomplete_opponent_battles", 20)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                digest.markdown([self.baseline], dict(self.battles, **{key: value}), self.trades)
        for version in (0, 2, True):
            with self.assertRaises(ValueError):
                digest.markdown([self.baseline], self.battles, dict(self.trades, schema_version=version))
        self.trades["priorities"][0]["species_id"] = "x | bad\n# injected"
        with self.assertRaises(ValueError):
            self.render()

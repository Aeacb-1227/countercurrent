"""Real module/API boundaries for the October 11 audit defects."""
from dataclasses import replace
from datetime import date
import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest

from countercurrent.app import Application, make_server
from countercurrent.competitive_pipeline import optimize_against_scenarios
from countercurrent.meta_opponent_log import MetaOpponentTeam, project_private, report
from countercurrent.opponent_scenario import OpponentScenario
from countercurrent.policy_evaluator import PolicyResult
from countercurrent.search_pipeline import improve_team
from countercurrent.team_optimizer import ScenarioResult, TeamCandidate
from countercurrent.team_search import generate_replacements
from countercurrent.today_log import LoggedBattle, append_battle, read_log


class AuditModuleTests(unittest.TestCase):
    def test_native_pipeline_and_hidden_backline_invariance(self):
        own = TeamCandidate(("a", "b", "c"), order=("c", "a", "b"))
        observations = []
        def policy(state):
            observations.append(state)
            return PolicyResult(0.75, 0.1)
        scenario = OpponentScenario(("lead", "hidden-a", "hidden-b"), known_lead="lead")
        ranked = optimize_against_scenarios([own], [scenario, replace(
            scenario, opponent_team=("lead", "hidden-c", "hidden-d"))], policy)
        self.assertEqual(ranked[0].score, 0.75)
        self.assertEqual(ranked[0].uncertainty, 0.1)
        self.assertEqual(observations[0], observations[1])
        self.assertEqual(observations[0]["team"], own)
        self.assertNotIn("opponent_team", observations[0])

    def test_replacements_reuse_generator_for_all_slots(self):
        team = ("a", "b", "c")
        self.assertEqual(list(generate_replacements(team, ["d", "e", "d"])),
                         list(generate_replacements(team, iter(["d", "e", "d"]))))
        self.assertEqual({x.replacement_slot for x in generate_replacements(team, iter(["d"]))},
                         {0, 1, 2})

    def test_search_reuses_both_iterators_across_generations(self):
        seed = TeamCandidate(("a", "b", "c"))
        def evaluate(team, scenario):
            return ScenarioResult(sum(member in {"d", "e", "f"} for member in team.members))
        listed = improve_team(seed, ["d", "e", "f"], [object()], evaluate, generations=3)
        generated = improve_team(seed, iter(["d", "e", "f"]), iter([object()]),
                                 evaluate, generations=3)
        self.assertEqual(listed, generated)
        self.assertEqual(len(generated[1]), 3)
        self.assertEqual(set(generated[0].members), {"d", "e", "f"})

    def test_meta_cosmetic_keys_preserve_raw_forms_and_aliases(self):
        raw = MetaOpponentTeam("test", "1", date(2026, 10, 11), None,
                               "test", "great", "self_report",
                               (" Talonflame ", "Quagsire", "Mr.  Mime"))
        same = replace(raw, battle_id="2", opponent_team=("talonflame", "quagsire", "mr. mime"))
        other = replace(raw, battle_id="3", opponent_team=("talonflame_shadow", "quagsire", "mr_mime"))
        summary = report([raw, same, other], format_id="test")
        self.assertEqual(summary["teams"][0]["count"], 2)
        self.assertEqual(summary["leads"][0], {"species": "talonflame", "count": 2})
        self.assertEqual(len(summary["species"]), 5)
        self.assertEqual(raw.as_record()["opp_lead"], " Talonflame ")
        with self.assertRaisesRegex(ValueError, "repeat"):
            replace(raw, opponent_team=("Mr.  Mime", "mr. mime", "quagsire"))

    def test_append_rejects_duplicates_but_legacy_rows_remain_readable(self):
        row = LoggedBattle("old", date(2026, 10, 11), "test", ("a", "b", "c"),
                           ("Mr.  Mime", "mr. mime", "quagsire"), "W")
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "battles.jsonl"
            path.write_text(json.dumps(row.as_record()) + "\n")
            self.assertEqual(read_log(path), (row,))
            with self.assertRaisesRegex(ValueError, "repeat"):
                append_battle(path, replace(row, battle_id="new"))
            self.assertEqual(read_log(path), (row,))

    def test_old_schema_has_unknown_league_and_explicit_projection_cannot_relabel(self):
        old = LoggedBattle("old", date(2026, 10, 11), "test", ("a", "b", "c"), ("x", "y", "z"), "W")
        record = json.loads(json.dumps(old.as_record()))
        del record["league"]
        loaded = LoggedBattle.from_record(record)
        self.assertIsNone(loaded.league)
        with self.assertRaisesRegex(ValueError, "unknown"):
            project_private(loaded)
        self.assertEqual(project_private(loaded, league="ultra").league, "ultra")
        with self.assertRaisesRegex(ValueError, "conflicts"):
            project_private(replace(loaded, league="ultra"), league="great")

    def test_tolerant_reader_excludes_all_conflicting_copies_and_keeps_strict_default(self):
        row = LoggedBattle("same", date(2026, 10, 11), "test", ("a", "b", "c"), ("x", "y", "z"), "W")
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "battles.jsonl"
            path.write_text("".join(json.dumps(item.as_record()) + "\n" for item in
                                   [row, replace(row, opponents_seen=("q", "y", "z")), row,
                                    replace(row, battle_id="good")]))
            with self.assertRaisesRegex(ValueError, "Conflicting"):
                read_log(path)
            diagnostics = []
            self.assertEqual([item.battle_id for item in read_log(path, diagnostics=diagnostics)], ["good"])
            self.assertEqual(len(diagnostics), 2)


class AuditHttpTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.app = Application(self.temp.name)
        self.server = make_server(self.app, 0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.app.close()
        self.temp.cleanup()

    def request(self, path, payload=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=10)
        headers = {"X-Countercurrent-Token": self.app.token, "Content-Type": "application/json"}
        conn.request("GET" if payload is None else "POST", path,
                     None if payload is None else json.dumps(payload), headers)
        response = conn.getresponse()
        status, result = response.status, json.loads(response.read())
        conn.close()
        return status, result

    def save(self, **changes):
        return self.request("/api/log", {"observed_date": "2026-10-11", "format_id": "test",
            "league": "great", "your_team": ["a", "b", "c"],
            "opponents_seen": ["x", "y", "z"], "result": "W", **changes})

    def test_duplicate_save_rejected_before_any_write(self):
        status, result = self.save(opponents_seen=["Talonflame", " talonflame ", "quagsire"])
        self.assertEqual(status, 400)
        self.assertIn("repeat", result["error"])
        self.assertFalse((Path(self.temp.name) / "battles.private.jsonl").exists())

    def test_legacy_duplicate_is_reported_and_can_be_deleted_without_poisoning_meta(self):
        old = LoggedBattle("legacy", date(2026, 10, 11), "bad-format", ("a", "b", "c"),
                           ("talonflame", "talonflame", "quagsire"), "W")
        path = Path(self.temp.name) / "battles.private.jsonl"
        path.write_text(json.dumps(old.as_record()) + "\n")
        self.assertEqual(self.save()[0], 200)
        status, good = self.request("/api/meta-log?format_id=test")
        self.assertEqual(status, 200)
        self.assertEqual(good["summary"]["complete_opponent_teams"], 1)
        status, bad = self.request("/api/meta-log?format_id=bad-format")
        self.assertEqual(status, 200)
        self.assertEqual(bad["summary"]["complete_opponent_teams"], 0)
        self.assertEqual(bad["diagnostics"][0]["battle_id"], "legacy")
        self.assertIn("repeat", bad["diagnostics"][0]["reason"])
        self.assertNotIn("your_team", json.dumps(bad))
        self.assertEqual(self.request("/api/log-delete", {"battle_id": "legacy"})[0], 200)
        self.assertEqual(self.request("/api/meta-log?format_id=bad-format")[1]["diagnostics"], [])

    def test_malformed_journal_row_does_not_disable_meta_or_mutate_file(self):
        self.assertEqual(self.save()[0], 200)
        path = Path(self.temp.name) / "battles.private.jsonl"
        with path.open("a") as stream:
            stream.write('{invalid json\n')
        before = path.read_bytes()
        status, result = self.request("/api/meta-log?format_id=test")
        self.assertEqual(status, 200)
        self.assertEqual(len(result["records"]), 1)
        self.assertEqual(result["diagnostics"][0]["line"], 2)
        self.assertEqual(path.read_bytes(), before)

    def test_records_and_summary_share_explicit_or_inferred_league(self):
        ultra = MetaOpponentTeam("example", "1", date(2026, 10, 11), None,
                                 "shared", "ultra", "self_report", ("x", "y", "z"))
        self.assertEqual(self.request("/api/meta-log-import", {"records": [ultra.as_record()]})[0], 200)
        status, single = self.request("/api/meta-log?format_id=shared")
        self.assertEqual(status, 200)
        self.assertEqual(single["summary"]["league"], "ultra")
        self.assertEqual(len(single["records"]), single["summary"]["complete_opponent_teams"])
        great = replace(ultra, battle_id="2", league="great")
        self.assertEqual(self.request("/api/meta-log-import", {"records": [great.as_record()]})[0], 200)
        self.assertEqual(self.request("/api/meta-log?format_id=shared")[0], 400)
        for league in ("great", "ultra"):
            status, scoped = self.request("/api/meta-log?format_id=shared&league=" + league)
            self.assertEqual(status, 200)
            self.assertEqual(len(scoped["records"]), 1)
            self.assertEqual(scoped["summary"]["complete_opponent_teams"], 1)
            self.assertEqual(scoped["records"][0]["league"], league)

    def test_old_invalid_meta_row_cannot_poison_other_valid_teams(self):
        valid = MetaOpponentTeam("example", "good", date(2026, 10, 11), None,
                                 "test", "great", "self_report", ("x", "y", "z"))
        bad = {**valid.as_record(), "battle_id": "bad", "opp_lead": "Mr.  Mime",
               "opp_second": "mr. mime"}
        path = Path(self.temp.name) / "opponents.meta.private.jsonl"
        path.write_text(json.dumps(bad) + "\n" + json.dumps(valid.as_record()) + "\n")
        before = path.read_bytes()
        status, result = self.request("/api/meta-log?format_id=test")
        self.assertEqual(status, 200)
        self.assertEqual(result["summary"]["complete_opponent_teams"], 1)
        self.assertEqual(result["diagnostics"][0]["store"], "opponent_meta")
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(self.request("/api/meta-log?format_id=unrelated")[0], 200)

    def test_unknown_journal_league_is_not_assumed_great(self):
        self.assertEqual(self.save(league=None)[0], 200)
        status, result = self.request("/api/meta-log?format_id=test")
        self.assertEqual(status, 200)
        self.assertEqual(result["records"], [])
        self.assertIn("league", result["diagnostics"][0]["reason"])
        self.assertEqual(self.request("/api/log?format_id=test")[1]["report"]["distinct_battles"], 1)

    def test_private_ultra_projection_uses_saved_scope(self):
        self.assertEqual(self.save(league="ultra")[0], 200)
        status, result = self.request("/api/meta-log?format_id=test&league=ultra")
        self.assertEqual(status, 200)
        self.assertEqual(result["summary"]["complete_opponent_teams"], 1)
        self.assertEqual(result["records"][0]["league"], "ultra")
        self.assertEqual(self.request("/api/meta-log?format_id=test&league=great")[1]["records"], [])

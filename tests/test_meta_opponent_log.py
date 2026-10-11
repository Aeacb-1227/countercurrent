"""Meta log is a *complete-opponent-only* evidence stream, never a win-rate source."""
import csv
import tempfile
import unittest
from datetime import date
from pathlib import Path

from countercurrent.meta_opponent_log import (
    MetaOpponentTeam, FIELDS, import_jsonl, parse_csv, project_private, read_jsonl,
    render_csv, report
)
from countercurrent.today_log import LoggedBattle


def record(bid, team=("Clodsire", "Charjabug", "Talonflame"), *, source="contributor-a"):
    return MetaOpponentTeam(
        source, bid, date(2026, 10, 11), None,
        "great-mega", "great", "self_report", team,
    )


def played(bid, team, outcome):
    return LoggedBattle(bid, date(2026, 10, 11), "great-mega",
                        ("Talonflame", "Azumarill", "Clodsire"), team, outcome, 2050, league="great")


class MetaOnlyTests(unittest.TestCase):
    def test_result_and_owner_fields_not_accepted_in_meta(self):
        row = record("1").as_record()
        for field in ("result", "win", "rating", "elo_before", "our_lead",
                      "your_team", "your_movesets", "notes", "performance"):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "opponent-team fields"):
                MetaOpponentTeam.from_record({**row, field: "secret"})

    def test_unknown_and_short_teams_rejected(self):
        for team in (("Clodsire", "Charjabug", "?"),
                     ("Clodsire", "Charjabug", ""),
                     ("Clodsire", "Unknown", "Talonflame"),
                     ("Clodsire", "Charjabug"),
                     ("Clodsire", "Clodsire", "Talonflame")):
            with self.subTest(team=team), self.assertRaises(ValueError):
                record("1", team)

    def test_private_project_only_complete_teams_regardless_of_wins(self):
        a = played("1", ("Clodsire", "Charjabug", "Talonflame"), "W")
        b = played("2", ("Clodsire", "Charjabug", "Talonflame"), "L")
        self.assertIsNone(project_private(played("3", ("Morpeko",), "L")))
        self.assertIsNone(project_private(played("4", ("Talonflame", "Azumarill"), "W")))
        visible = [project_private(a), project_private(b)]
        self.assertEqual(visible[0].opponent_team, visible[1].opponent_team)
        self.assertEqual(report(visible, format_id="great-mega")["teams"][0]["count"], 2)
        for row in visible:
            self.assertEqual(set(row.as_record()), set(FIELDS))
            for forbidden in ("result", "rating", "our_lead", "your_team", "elo_before"):
                self.assertNotIn(forbidden, row.as_record())

    def test_csv_roundtrip_and_conflicting_duplicates(self):
        rows = (record("1"), record("2", ("Quagsire", "Magnezone", "Altaria")))
        parsed = parse_csv(render_csv(rows))
        self.assertEqual(rows, parsed)
        self.assertEqual(parse_csv(render_csv((rows[0], rows[0]))), (rows[0],))
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            render_csv((rows[0], record("1", ("Quagsire", "Magnezone", "Altaria"))))
        with self.assertRaisesRegex(ValueError, "opponent-only"):
            parse_csv("battle_id,result,opp_lead\nabc,L,Quagsire\n")

    def test_local_import_sanitized_atomic_idempotent_and_no_outcomes(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "meta.jsonl"
            a = record("1").as_record()
            self.assertEqual(import_jsonl(path, [a])["added"], 1)
            self.assertEqual(import_jsonl(path, [a])["added"], 0)
            self.assertEqual(len(read_jsonl(path)), 1)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            with self.assertRaisesRegex(ValueError, "opponent-team fields"):
                import_jsonl(path, [{**record("2").as_record(), "result": "W"}])
            self.assertEqual(len(read_jsonl(path)), 1)


if __name__ == "__main__":
    unittest.main()

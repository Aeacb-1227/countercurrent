"""The committed 6 November 2026 owner note loads through the existing adapters."""
import csv
import io
import unittest
from datetime import date
from pathlib import Path

from countercurrent.meta_opponent_log import parse_csv, render_csv, report
from countercurrent.observations import Observation, lead_distribution, read_jsonl
from countercurrent.owner_log_adapter import (
    OwnerSession, export_observations, opponent_meta_rows, parse_owner_log,
    parse_owner_session, render_owner_session, shorthand_to_csv,
)

ROOT = Path(__file__).resolve().parents[1]
BATTLE_DIR = ROOT / "data" / "battle_logs"
META_DIR = ROOT / "data" / "meta"
RAW_PATH = BATTLE_DIR / "2026-11-06-received.txt"
BATTLE_PATH = BATTLE_DIR / "2026-11-06-received.csv"
SESSION_PATH = BATTLE_DIR / "2026-11-06-received-session.csv"
META_PATH = META_DIR / "2026-11-06-received-opponents.csv"

RAW = """Jellicent, Drapion, Azumarill L
Florges, Forretress, Altaria L
Shadow Mightyena, Charjabug, Shadow Dragonair W
Forretress, Dunsparce, Mimikyu W
Altaria, Melmetal, Mega Sableye L
-2183
Kingdra, Sableye, Furret W
Greninja, Sableye, Abomasnow W
Ampharos, Cradily, Gourgeist W
Quagsire, Fearow, Melmetal L
Cramorant, Mimikyu, Shadow Quagsire W
-2227
"""
LEAD_NOTE = (
    "at the start I led with Nidoqueen, and eventually switched to Nido "
    "because of the opponents I was seeing."
)
CLARIFICATION = (
    "Started the session leading Nidoqueen and switched to a Cramorant lead "
    "after a few battles. The exact battle where he switched is unknown."
)
TEAM = ("Cramorant", "Nidoqueen", "Tinkaton")
ROTATION = "2026-11-03 to 2026-11-10"
RECEIVED = date(2026, 11, 6)
OPPONENTS = (
    ("Jellicent", "Drapion", "Azumarill", "loss", 2183),
    ("Florges", "Forretress", "Altaria", "loss", 2183),
    ("Shadow Mightyena", "Charjabug", "Shadow Dragonair", "win", 2183),
    ("Forretress", "Dunsparce", "Mimikyu", "win", 2183),
    ("Altaria", "Melmetal", "Mega Sableye", "loss", 2183),
    ("Kingdra", "Sableye", "Furret", "win", 2227),
    ("Greninja", "Sableye", "Abomasnow", "win", 2227),
    ("Ampharos", "Cradily", "Gourgeist", "win", 2227),
    ("Quagsire", "Fearow", "Melmetal", "loss", 2227),
    ("Cramorant", "Mimikyu", "Shadow Quagsire", "win", 2227),
)


def session_record() -> OwnerSession:
    return OwnerSession(
        RECEIVED, None, "Great League", "Mega Edition", ROTATION, TEAM,
        "Nidoqueen", "Cramorant", "", "a few battles", LEAD_NOTE, CLARIFICATION,
    )


def battle_csv() -> str:
    return shorthand_to_csv(
        RAW, reported_date=RECEIVED, league="Great League",
        cup="Mega Edition", cup_rotation=ROTATION,
    )


def loaded_battles() -> tuple[Observation, ...]:
    return parse_owner_log(
        battle_csv(), format_id="great-mega", expected_cup="Mega Edition",
    )


class CommittedOwnerLogTests(unittest.TestCase):
    def test_verbatim_note_is_unchanged(self):
        self.assertEqual(RAW_PATH.read_text(encoding="utf-8"), RAW)
        self.assertIn("-2183\n", RAW)
        self.assertNotIn("Nidoqueen", RAW)

    def test_converted_battles_match_the_shorthand_and_load(self):
        self.assertEqual(BATTLE_PATH.read_text(encoding="utf-8"), battle_csv())
        rows = parse_owner_log(
            BATTLE_PATH.read_text(encoding="utf-8"),
            format_id="great-mega", expected_cup="Mega Edition",
        )
        self.assertEqual(rows, loaded_battles())
        self.assertEqual(len(rows), 10)
        self.assertEqual(
            read_jsonl(export_observations(rows).splitlines()), rows)
        for index, (lead, second, third, result, rating_after) in enumerate(OPPONENTS, 1):
            row = rows[index - 1]
            set_number = 1 if index <= 5 else 2
            position = index if index <= 5 else index - 5
            self.assertEqual(row.battle_id, f"received-2026-11-06-set{set_number}-{position:02d}")
            self.assertIsNone(row.observed_date)
            self.assertEqual(row.reported_date, RECEIVED)
            self.assertIsNone(row.rating)
            self.assertEqual(row.rating_after_set, rating_after)
            self.assertEqual(row.opponent_lead, lead)
            self.assertEqual(row.opponent_backline, (second, third))
            self.assertEqual(row.result, result)
            self.assertEqual(row.league, "great")
            self.assertEqual(row.cup_rotation, ROTATION)
            self.assertEqual(row.source_kind, "self_report")
            self.assertNotIn("session_opening_lead", Observation.__dataclass_fields__)
        text = BATTLE_PATH.read_text(encoding="utf-8")
        self.assertNotIn("-2183", text)
        self.assertNotIn("Nidoqueen", text)
        self.assertNotIn("Tinkaton", text)
        self.assertNotIn(LEAD_NOTE, text)
        header = next(csv.reader(io.StringIO(text)))
        self.assertNotIn("owner_lead", header)
        self.assertNotIn("your_team", header)
        for row in csv.DictReader(io.StringIO(text)):
            self.assertEqual(row["date_time_local"], "")
            self.assertEqual(row["elo_before"], "")
            self.assertEqual(row["video_file_ref"], "")

    def test_session_leads_are_not_assigned_to_battles(self):
        rendered = render_owner_session((session_record(),))
        self.assertEqual(SESSION_PATH.read_text(encoding="utf-8"), rendered)
        loaded = parse_owner_session(rendered)
        self.assertEqual(loaded, (session_record(),))
        session = loaded[0]
        self.assertIsNone(session.battle_date)
        self.assertEqual(session.reported_date, RECEIVED)
        self.assertEqual(session.owner_team_named_order, TEAM)
        self.assertEqual(session.session_opening_lead, "Nidoqueen")
        self.assertEqual(session.session_later_lead, "Cramorant")
        self.assertEqual(session.lead_switch_battle, "")
        self.assertEqual(session.lead_switch_phrase, "a few battles")
        self.assertEqual(session.lead_note_verbatim, LEAD_NOTE)
        self.assertEqual(session.lead_clarification, CLARIFICATION)
        self.assertNotIn("set1", rendered)
        self.assertNotEqual(session.owner_team_named_order[0], session.session_opening_lead)
        with self.assertRaisesRegex(ValueError, "not one of the named teammates"):
            OwnerSession(
                RECEIVED, None, "Great League", "Mega Edition", ROTATION, TEAM,
                "Nidoqueen", "Nido", "", "a few battles", LEAD_NOTE, CLARIFICATION,
            )

    def test_undated_battles_are_not_treated_as_the_receipt_day(self):
        stats = lead_distribution(
            loaded_battles(), format_id="great-mega", league="great",
            source_kind="self_report", as_of=RECEIVED,
            rating_min=2100, rating_max=2300,
        )
        self.assertEqual(stats["excluded_unknown_battle_date"], 10)
        self.assertEqual(stats["eligible_battles"], 0)
        self.assertEqual(stats["known_leads"], 0)

    def test_opponent_summary_drops_results_rating_and_his_team(self):
        expected = render_csv(opponent_meta_rows(loaded_battles()))
        self.assertEqual(META_PATH.read_text(encoding="utf-8"), expected)
        meta = parse_csv(expected)
        self.assertEqual(len(meta), 10)
        self.assertIsNone(meta[0].observed_date)
        self.assertEqual(meta[0].reported_date, RECEIVED)
        self.assertEqual(meta[0].format_id, "great-mega")
        self.assertEqual(meta[0].league, "great")
        self.assertEqual(meta[0].opponent_team, OPPONENTS[0][:3])
        summary = report(meta, format_id="great-mega", league="great")
        self.assertEqual(summary["complete_opponent_teams"], 10)
        self.assertEqual(summary["unknown_actual_battle_date"], 10)
        for banned in ("Nidoqueen", "Tinkaton", "2183", "2227", "switched to Nido"):
            self.assertNotIn(banned, expected)
        self.assertNotIn("result", meta[0].as_record())

    def test_shorthand_does_not_require_sets_of_five_or_invent_a_lead(self):
        text = "Azumarill, Altaria, Skarmory W\nQuagsire, Mandibuzz, Lickitung L\n-2000\n"
        converted = shorthand_to_csv(
            text, reported_date=RECEIVED, league="Great League", cup="Open",
        )
        rows = parse_owner_log(converted, format_id="great", expected_cup="Open")
        self.assertEqual(len(rows), 2)
        self.assertIsNone(rows[0].rating)
        self.assertEqual(rows[0].rating_after_set, 2000)
        self.assertIsNone(rows[0].observed_date)
        self.assertNotIn("owner_lead", converted)

    def test_battle_rows_reject_trainer_names_and_per_battle_leads(self):
        base = (
            "battle_id,date_time_local,league,cup,elo_before,opp_lead,opp_second,"
            "opp_third,result,video_file_ref,reviewed,{extra}\n"
            "a,2026-11-01 00:00,Great League,Open,,A,B,C,W,,True,secret\n"
        )
        for extra in ("trainer", "owner_lead"):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                parse_owner_log(
                    base.format(extra=extra), format_id="great", expected_cup="Open",
                )

    def test_blank_battle_date_needs_a_receipt_date(self):
        text = (
            "battle_id,date_time_local,league,cup,elo_before,opp_lead,opp_second,"
            "opp_third,result,video_file_ref,reviewed\n"
            "a,,Great League,Open,,A,B,C,W,,True\n"
        )
        with self.assertRaisesRegex(ValueError, "received"):
            parse_owner_log(text, format_id="great", expected_cup="Open")

    def test_committed_folder_has_no_videos(self):
        suffixes = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v", ".3gp"}
        for folder in (BATTLE_DIR, META_DIR):
            for path in folder.iterdir():
                self.assertNotIn(path.suffix.casefold(), suffixes)


if __name__ == "__main__":
    unittest.main()

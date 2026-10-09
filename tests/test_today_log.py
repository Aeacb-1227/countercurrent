"""Offline, private, chronology-safe field use of same-day GBL logging."""
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from countercurrent.today_log import (
    LoggedBattle, append_battle, read_log, personal_report, main
)


def game(n, *, opponents=("stunfisk",), result="L",
         team=("cramorant","melmetal","altaria"),
         fmt="great-mega", date_seen=date(2026,10,9)):
    return LoggedBattle(str(n),date_seen,fmt,team,opponents,result,2050)


class TodayLogTests(unittest.TestCase):
    def test_two_of_two_stunfisk_never_turns_into_a_meta_weight(self):
        report=personal_report(
            (game(1),game(2,opponents=("stunfisk","quagsire"))),
            format_id="great-mega")
        self.assertEqual(report["status"],"small_sample_observations_only")
        self.assertEqual(report["distinct_battles"],2)
        self.assertEqual(report["lead_sightings"][0]["count"],2)
        self.assertIsNone(report["lead_sightings"][0]["observed_fraction"])
        self.assertIsNone(report["observed_team_win_share"])
        self.assertFalse(report["eligible_as_opponent_probability_weights"])
        self.assertFalse(report["team_advice_auto_updated"])

    def test_twenty_battles_are_descriptive_not_population_weights(self):
        rows=tuple(game(i,opponents=("stunfisk",) if i<2 else
                   ("cramorant","ninetales"),result="W" if i%2 else "L")
                   for i in range(20))
        report=personal_report(rows,format_id="great-mega")
        self.assertEqual(report["status"],"descriptive_personal_trends_only")
        self.assertEqual(report["distinct_battles"],20)
        self.assertEqual(report["observed_team_win_share"],0.5)
        self.assertEqual(report["lead_sightings"][1]["count"],2)
        self.assertEqual(report["lead_sightings"][1]["observed_fraction"],0.1)
        self.assertFalse(report["meta_population_estimate_available"])
        self.assertFalse(report["eligible_as_opponent_probability_weights"])

    def test_cosmetic_spelling_does_not_create_fake_meta_species(self):
        report=personal_report(
            (game(1,opponents=("Stunfisk",)),
             game(2,opponents=("  stunfisk  ",))),
            format_id="great-mega")
        self.assertEqual(len(report["lead_sightings"]),1)
        self.assertEqual(report["lead_sightings"][0]["count"],2)
        with self.assertRaisesRegex(ValueError,"Omit unseen"):
            game(3,opponents=("stunfisk","?"))
        with self.assertRaisesRegex(ValueError,"Omit unseen"):
            game(4,opponents=("unknown",))

    def test_move_changes_are_not_pooled_as_one_team_performance(self):
        from dataclasses import replace
        moves=(
            ("Peck","Surf","Fly"),
            ("Thunder Shock","Rock Slide","Super Power"),
            ("Dragon Breath","Sky Attack","Dragon Pulse"),
        )
        changed=(moves[0],("Thunder Shock","Double Iron Bash","Super Power"),
                 moves[2])
        records=tuple(replace(game(i,result="W"),your_movesets=moves)
                      for i in range(10))
        records+=tuple(replace(game(i+10,result="L"),
                               your_movesets=changed) for i in range(10))
        combined=personal_report(records,format_id="great-mega")
        self.assertEqual(combined["distinct_battles"],20)
        self.assertEqual(combined["distinct_team_loadouts"],2)
        self.assertEqual(combined["move_set_variants_present"],2)
        self.assertIsNone(combined["observed_team_win_share"])
        self.assertFalse(combined["eligible_as_opponent_probability_weights"])
        exact=personal_report(records,format_id="great-mega",
                              your_movesets=moves)
        self.assertEqual(exact["distinct_battles"],10)
        self.assertEqual(exact["move_set_variants_present"],1)
        self.assertIsNone(exact["observed_team_win_share"])

    def test_old_jsonl_roundtrip_and_explicit_moves(self):
        from dataclasses import replace
        from countercurrent.today_log import _parse_movesets
        moves=_parse_movesets(
            "Peck|Dive|Fly;Thunder Shock|Double Iron Bash|Dynamic Punch;"
            "Dragon Breath|Moonblast|Flamethrower")
        row=replace(game(1),your_movesets=moves)
        self.assertEqual(LoggedBattle.from_record(
            json.loads(json.dumps(row.as_record()))),row)
        old=game(2)
        old_dict=json.loads(json.dumps(old.as_record()))
        del old_dict["your_movesets"]
        self.assertEqual(LoggedBattle.from_record(old_dict),old)
        with self.assertRaisesRegex(ValueError,"nested arrays"):
            LoggedBattle.from_record({**json.loads(json.dumps(row.as_record())),
                                      "your_movesets":"Peck Dive Fly"})
        with self.assertRaisesRegex(ValueError,"Duplicate charged"):
            _parse_movesets("Peck|Dive|Dive;Thunder Shock|Dynamic Punch;"
                            "Dragon Breath|Moonblast")
        with self.assertRaisesRegex(ValueError,"three exact"):
            _parse_movesets("Peck|Dive|Fly;Thunder Shock|Dynamic Punch")
        with self.assertRaisesRegex(ValueError,"Omit unseen"):
            _parse_movesets("Peck|Dive|Fly;Thunder Shock|unknown;"
                            "Dragon Breath|Moonblast")

    def test_unknown_opponent_third_stays_unseen(self):
        report=personal_report((game(1,opponents=("stunfisk","cramorant")),),
                               format_id="great-mega")
        self.assertEqual(report["any_position_sightings"],
                         [{"pokemon":"cramorant","count":1,
                           "observed_fraction":None},
                          {"pokemon":"stunfisk","count":1,
                           "observed_fraction":None}])
        self.assertTrue(report["unseen_opponents_are_censored"])

    def test_distinct_team_and_format_filters_and_rejected_fake_params(self):
        rows=(game(1),game(2,team=("melmetal","cramorant","altaria")),
              game(3,fmt="ultra"))
        report=personal_report(rows,format_id="great-mega",
                   your_team=("cramorant","melmetal","altaria"))
        self.assertEqual(report["distinct_battles"],1)
        for invalid in (True,False,0,2.3,9):
            with self.subTest(value=invalid):
                with self.assertRaises(ValueError):
                    personal_report(rows,format_id="great-mega",
                                    min_trend_battles=invalid)

    def test_duplicate_id_and_bad_fields_do_not_corrupt_statistics(self):
        same=game("one")
        res=personal_report((same,same),format_id="great-mega")
        self.assertEqual(res["distinct_battles"],1)
        with self.assertRaisesRegex(ValueError,"Conflicting duplicate"):
            personal_report((same,game("one",result="W")),
                            format_id="great-mega")
        bad=same.as_record()
        bad["opponents_seen"]="stunfisk"
        with self.assertRaisesRegex(ValueError,"arrays"):
            LoggedBattle.from_record(bad)
        bad=same.as_record()
        bad["opponent_future_team"]="quagsire"
        with self.assertRaisesRegex(ValueError,"Unexpected"):
            LoggedBattle.from_record(bad)

    def test_local_append_read_and_cli_report_without_remote_upload(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"private"/"battles.jsonl"
            append_battle(path,game(1))
            self.assertEqual(read_log(path),(game(1),))
            self.assertEqual(path.stat().st_mode & 0o777,0o600)
            with self.assertRaisesRegex(ValueError,"Duplicate battle"):
                append_battle(path,game(1))
            self.assertEqual(len(read_log(path)),1)
            self.assertEqual(main(["--file",str(path),"add","--format","great-mega",
                                   "--team","cramorant,melmetal,altaria",
                                   "--opponents","stunfisk,quagsire",
                                   "--result","L","--date","2026-10-09"]),0)
            self.assertEqual(len(read_log(path)),2)

    def test_deny_private_data_path_inside_git_checkout(self):
        import countercurrent.today_log as module
        with self.assertRaisesRegex(ValueError,"outside the Git repository"):
            append_battle(module.REPO_ROOT / "owner_private_battles.jsonl",
                          game(1))


if __name__ == "__main__":
    unittest.main()

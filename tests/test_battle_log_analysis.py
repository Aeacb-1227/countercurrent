"""Rich owner notes, conservative denominators and no hindsight attribution."""
import csv
from dataclasses import replace
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest

from countercurrent.battle_log_analysis import analyze_battles, analyze_directory
from countercurrent.battle_log_details import (
    BattleDetails, BattleSwitch, OPTIONAL_BATTLE_COLUMNS, ShieldUse,
)
from countercurrent.cli import run
from countercurrent.meta_opponent_log import render_csv
from countercurrent.observations import read_jsonl
from countercurrent.owner_log_adapter import (
    BATTLE_COLUMNS, EXPECTED, export_observations, opponent_meta_rows, parse_owner_log,
)


ROOT = Path(__file__).resolve().parents[1]


def record(identifier="battle-1", **changes):
    row = dict(battle_id=identifier, date_time_local="", reported_date="2026-11-06",
               league="Great League", cup="Mega Edition", elo_before="",
               opp_lead="Dunsparce", opp_second="?", opp_third="", result="L",
               video_file_ref="", reviewed="True")
    row.update(changes)
    return row


def csv_text(rows, *, rich=True):
    out = StringIO()
    writer = csv.DictWriter(out, fieldnames=(*BATTLE_COLUMNS,
                           *(OPTIONAL_BATTLE_COLUMNS if rich else ())))
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def parse(*rows):
    return parse_owner_log(csv_text(rows), format_id="great-mega", expected_cup="Mega Edition")


def summary(*rows, minimum=10):
    return analyze_battles(parse(*rows), min_sample=minimum)["groups"][0]


def indexed(table, field):
    return {row[field]: row for row in table}


class RichBattleLogTests(unittest.TestCase):
    def test_legacy_csv_is_unchanged_and_details_stay_absent(self):
        rows = parse_owner_log(csv_text([record()], rich=False),
                               format_id="great-mega", expected_cup="Mega Edition")
        self.assertIsNone(rows[0].battle_details)
        self.assertNotIn("battle_details", json.loads(export_observations(rows)))
        self.assertEqual(read_jsonl(export_observations(rows).splitlines()), rows)

    def test_rich_csv_jsonl_round_trip_and_no_meta_leak(self):
        shields = [{"side": "self", "when": "first Earthquake", "turn": 20, "phase": "opening"},
                   {"side": "opponent", "when": "last attack", "turn": 90, "phase": "endgame"}]
        switches = [{"side": "self", "when": "after the shield", "turn": 21,
                     "from_pokemon": "Nidoqueen", "to_pokemon": "Cramorant", "kind": "voluntary"}]
        rows = parse(record(my_lead="Nidoqueen", my_shields_used="1", opp_shields_used="2",
                            shield_events=json.dumps(shields), switches=json.dumps(switches),
                            turning_point="Switched too late, lost alignment.", problem_category="play_decision",
                            opponent_moves_seen='[["Dunsparce","BITE"]]',
                            opp_second="Azumarill", opp_third="Serperior"))
        details = rows[0].battle_details
        self.assertEqual(details.my_lead, "Nidoqueen")
        self.assertEqual(details.shield_events[0].turn, 20)
        self.assertEqual(details.switches[0].kind, "voluntary")
        self.assertEqual(rows[0].opponent_moves_seen, (("Dunsparce", "BITE"),))
        self.assertEqual(read_jsonl(export_observations(rows).splitlines()), rows)
        meta = render_csv(opponent_meta_rows(rows))
        for word in ("Nidoqueen", "Cramorant", "Earthquake", "play_decision", "BITE", "shield"):
            self.assertNotIn(word, meta)

    def test_known_zero_and_unknown_are_distinct_even_with_empty_events(self):
        zero, unknown = parse(record("zero", my_shields_used="0", shield_events="[]"),
                              record("unknown", shield_events="[]"))
        self.assertEqual(zero.battle_details.my_shields_used, 0)
        self.assertIsNone(unknown.battle_details.my_shields_used)
        self.assertEqual(unknown.battle_details.shield_events, ())

    def test_partial_shield_events_do_not_fill_missing_totals(self):
        row, = parse(record(shield_events='[{"side":"self","when":"early"}]', opp_shields_used="2"))
        self.assertIsNone(row.battle_details.my_shields_used)
        self.assertEqual(row.battle_details.opp_shields_used, 2)

    def test_invalid_annotations_fail_with_row_context(self):
        cases = [
            {"my_shields_used": "true"}, {"my_shields_used": "-1"},
            {"opp_shields_used": "3"}, {"my_shields_used": "1.0"},
            {"my_shields_used": "null"}, {"my_shields_used": '"1"'},
            {"shield_events": "{}"}, {"switches": "not-json"},
            {"shield_events": '[{"side":"both","when":"early"}]'},
            {"shield_events": '[{"side":"self"}]'},
            {"shield_events": '[{"side":"self","when":"early","turn":true}]'},
            {"shield_events": '[{"side":"self","when":"early","phase":"maybe"}]'},
            {"shield_events": '[{"side":"self","when":"early","typo":2}]'},
            {"my_shields_used": "0", "shield_events": '[{"side":"self","when":"early"}]'},
            {"switches": '[{"side":"self","when":"early","to_pokemon":""}]'},
            {"switches": '[{"side":"self","when":"early","to_pokemon":"A","kind":"fainted?"}]'},
            {"problem_category": "certainly_bad_team", "turning_point": "Lost."},
            {"problem_category": "team_matchup"}, {"turning_point": "x" * 501},
            {"opponent_moves_seen": '[["unseen third","BITE"]]'},
            {"opponent_moves_seen": '["BITE"]'},
            {"opponent_moves_seen": '"Dunsparce,BITE"'},
        ]
        for changes in cases:
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, "row 2"):
                parse(record(**changes))

    def test_events_reject_impossible_counts_and_reversed_turns(self):
        with self.assertRaises(ValueError):
            BattleDetails(shield_events=tuple(ShieldUse("self", "hit") for _ in range(3)))
        with self.assertRaises(ValueError):
            BattleDetails(switches=(BattleSwitch("self", "later", "A", turn=20),
                                    BattleSwitch("opponent", "earlier", "B", turn=10)))

    def test_conflicting_details_cannot_be_silently_deduplicated(self):
        with self.assertRaisesRegex(ValueError, "Conflicting duplicate"):
            parse(record(my_lead="Nidoqueen"), record(my_lead="Cramorant"))

    def test_jsonl_rejects_unvalidated_or_unknown_details(self):
        row = json.loads(export_observations(parse(record())))
        for details in ([], {"my_shields_used": True}, {"unknown": "field"}):
            row["battle_details"] = details
            with self.subTest(details=details), self.assertRaises(ValueError):
                read_jsonl([json.dumps(row)])


class AnalysisTests(unittest.TestCase):
    def test_lead_pairs_normalize_case_without_session_inference(self):
        group = summary(record("a", my_lead="Nidoqueen", result="W"),
                        record("b", my_lead=" nidoqueen ", opp_lead="dunsparce"),
                        record("c", my_lead="?"), record("d", opp_lead="?", my_lead="Cramorant"))
        pair, = group["by_my_lead_vs_opponent_lead"]
        self.assertEqual((pair["my_lead"], pair["opponent_lead"]), ("Nidoqueen", "Dunsparce"))
        self.assertEqual(pair["win_rate"], .5)
        self.assertEqual(pair["decisive_battles"], 2)
        self.assertEqual(group["coverage"]["missing_my_lead"], 1)
        self.assertEqual(group["coverage"]["missing_opponent_lead"], 1)

    def test_ties_unknown_results_and_tiny_samples(self):
        group = summary(record("win", result="W"), record("tie", result="T"),
                        record("unknown", result=""))
        rate = group["overall"]
        self.assertEqual((rate["wins"], rate["losses"], rate["ties"], rate["unknown_results"]), (1, 0, 1, 1))
        self.assertEqual(rate["win_rate"], 1)
        self.assertEqual(rate["decisive_battles"], 1)
        self.assertEqual(rate["sample_status"], "too_small")
        self.assertLess(rate["sample_interval_95"][0], .21)
        self.assertIsNone(summary(record(result="T"))["overall"]["win_rate"])
        self.assertEqual(summary(record(), minimum=1)["overall"]["sample_status"], "descriptive_only")

    def test_species_and_type_count_each_battle_once(self):
        group = summary(record(opp_lead="Azumarill", opp_second="Greninja", opp_third="azumarill"))
        species = indexed(group["vs_opponent_pokemon"], "pokemon")
        kinds = indexed(group["vs_opponent_type"], "type")
        self.assertEqual(species["Azumarill"]["battle_count"], 1)
        self.assertEqual(kinds["water"]["battle_count"], 1)
        self.assertIn("fairy", kinds)
        self.assertIn("dark", kinds)
        self.assertNotIn("none", kinds)

    def test_watch_flags_require_actual_type_and_observed_bite(self):
        group = summary(
            record("alolan", opp_lead="Alolan Marowak"),
            record("ground", opp_lead="Shadow Marowak", opp_second="Azumarill", opp_third="Serperior", result="W"),
            record("bite", opponent_moves_seen='[["Dunsparce","Bite"]]'),
            record("unknown"), record("rollout", opponent_moves_seen='[["Dunsparce","ROLLOUT"]]'),
            record("dual", opp_lead="Ludicolo"),
        )
        flags = group["watch_flags"]
        self.assertEqual(flags["marowak"]["battle_count"], 2)
        self.assertEqual(flags["ground"]["battle_count"], 1)
        self.assertEqual(flags["ground"]["win_rate"], 1)
        self.assertEqual(flags["water_grass"]["battle_count"], 2)
        self.assertEqual(flags["bite_dunsparce"]["battle_count"], 1)
        self.assertEqual(group["coverage"]["dunsparce_without_observed_fast_move"], 1)

    def test_plus_attack_is_not_conflated_with_base_bite(self):
        group = summary(record(opponent_moves_seen='[["Dunsparce","Bite+"]]'))
        self.assertEqual(group["watch_flags"]["bite_dunsparce"]["battle_count"], 0)

    def test_form_modifiers_resolve_without_combining_distinct_forms(self):
        group = summary(record("a", opp_lead="Alolan Ninetales"),
                        record("b", opp_lead="Shadow Alolan Ninetales"),
                        record("c", opp_lead="Mega Charizard X"),
                        record("d", opp_lead="ninetales"))
        species = indexed(group["vs_opponent_pokemon"], "pokemon")
        self.assertIn("Ninetales (Alolan)", species)
        self.assertIn("Ninetales (Alolan) (Shadow)", species)
        self.assertIn("Charizard (Mega X)", species)
        self.assertIn("Ninetales", species)

    def test_unresolved_or_unseen_types_stay_unknown(self):
        group = summary(record(opp_lead="Mysterymon", opp_second="?", opp_third="Unknown form"))
        self.assertEqual(group["vs_opponent_type"], [])
        self.assertEqual(group["coverage"]["unresolved_opponent_names"], {"unknown form": 1, "mysterymon": 1})
        self.assertEqual(group["coverage"]["incomplete_opponent_teams"], 1)
        self.assertEqual(group["watch_flags"]["water_grass"]["sample_status"], "no_decisive_results")

    def test_shared_types_do_not_assign_an_ambiguous_form(self):
        group = summary(record(opp_lead="Gourgeist", opp_second="Morpeko", opp_third="Shadow Giratina"))
        species = indexed(group["vs_opponent_pokemon"], "pokemon")
        self.assertIn("gourgeist", species)
        self.assertNotIn("Gourgeist (Average)", species)
        self.assertEqual(set(indexed(group["vs_opponent_type"], "type")),
                         {"ghost", "grass", "electric", "dark", "dragon"})
        self.assertEqual(group["coverage"]["unresolved_forms_with_shared_source_types"],
                         {"gourgeist": 1, "morpeko": 1, "shadow giratina": 1})

    def test_shield_patterns_preserve_zero_unknown_partial_events_and_timing(self):
        group = summary(
            record("win", result="W", my_shields_used="0", opp_shields_used="2"),
            record("loss1", my_shields_used="2", opp_shields_used="1",
                   shield_events='[{"side":"self","when":"first recorded","turn":60,"phase":"endgame"}]'),
            record("loss2", shield_events="[]"),
        )
        wins = group["shield_usage"]["win"]
        losses = group["shield_usage"]["loss"]
        self.assertEqual(wins["self"]["shields_used_distribution"]["0"], 1)
        self.assertEqual(losses["self"]["shields_used_distribution"], {"0": 0, "1": 0, "2": 1, "unknown": 1})
        self.assertEqual(losses["self"]["mean_shields_used_when_known"], 2)
        self.assertEqual(losses["self"]["mean_first_recorded_shield_turn"], 60)
        self.assertEqual(losses["self"]["phase_event_counts"], {"endgame": 1})
        self.assertEqual(losses["self"]["timing_sample_status"], "too_small")
        self.assertEqual(losses["opponent"]["mean_shields_used_when_known"], 1)

    def test_turning_points_group_only_loss_notes_and_require_explicit_attribution(self):
        group = summary(
            record("a", turning_point="Lost alignment", problem_category="team_matchup"),
            record("b", turning_point="lost   alignment", problem_category="play_decision"),
            record("c", turning_point="shielded the bait"),
            record("d", turning_point="Bad lead", problem_category="mixed"),
            record("e"), record("f", result="W", turning_point="Lost alignment"),
        )
        first = group["common_loss_turning_points"][0]
        self.assertEqual(first, {"turning_point": "lost alignment", "losses": 2, "battle_ids": ["a", "b"]})
        categories = group["loss_problem_attribution"]
        self.assertEqual({k: v["losses"] for k, v in categories.items()},
                         {"team_matchup": 1, "play_decision": 1, "mixed": 1, "unknown": 2})
        self.assertEqual(group["coverage"]["missing_loss_turning_point"], 1)

    def test_exact_duplicates_count_once_and_conflicts_fail(self):
        rows = parse(record())
        report = analyze_battles(rows * 2)
        self.assertEqual(report["battles"], 1)
        self.assertEqual(report["duplicate_rows_ignored"], 1)
        with self.assertRaises(ValueError):
            analyze_battles((*rows, replace(rows[0], result="win")))

    def test_leagues_and_formats_are_separated(self):
        row, = parse(record())
        report = analyze_battles([row, replace(row, battle_id="other-cup", format_id="halloween"),
                                 replace(row, battle_id="other-league", league="ultra")])
        self.assertEqual(len(report["groups"]), 3)

    def test_invalid_minimum_fails(self):
        for minimum in (True, 0, -1, 1.5):
            with self.subTest(minimum=minimum), self.assertRaises(ValueError):
                analyze_battles([], min_sample=minimum)


class DirectoryAndCliTests(unittest.TestCase):
    def test_all_committed_logs_load_without_counting_session_or_set_rows(self):
        report = analyze_directory(ROOT / "data/battle_logs")
        # This also accepts future real logs/annotations without pinning a census.
        expected_ids, expected_files = set(), 0
        for path in (ROOT / "data/battle_logs").rglob("*.csv"):
            with path.open() as source:
                reader = csv.DictReader(source)
                if EXPECTED.issubset(reader.fieldnames or ()):
                    expected_files += 1
                    expected_ids.update(row["battle_id"] for row in reader
                                        if row["reviewed"].casefold() in {"true", "yes", "1"})
        self.assertTrue(expected_ids)
        self.assertEqual(report["battles"], len(expected_ids))
        self.assertEqual(len(report["battle_csv_files"]), expected_files)
        self.assertEqual(sum(g["overall"]["battle_count"] for g in report["groups"]), len(expected_ids))
        self.assertTrue(report["skipped_non_battle_csv_files"])

    def test_cli_filters_recurses_and_preserves_rich_import(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "nested").mkdir()
            (root / "session.csv").write_text("session_opening_lead\nNidoqueen\n")
            text = csv_text([record(my_lead="Nidoqueen", my_shields_used="0")])
            (root / "battles.csv").write_text(text)
            (root / "nested/copy.csv").write_text(text)
            report = run(["analyze-battle-logs", "--log-dir", folder, "--league", "great",
                          "--cup", "MEGA EDITION", "--my-lead", "nidoqueen"])
            self.assertEqual(report["battles"], 1)
            self.assertEqual(report["duplicate_rows_ignored"], 1)
            self.assertEqual(report["skipped_non_battle_csv_files"], ["session.csv"])
            output = root / "observations.jsonl"
            run(["import-owner-log", "--input", str(root / "battles.csv"), "--cup", "Mega Edition",
                 "--format-id", "great-mega", "--output", str(output)])
            row, = read_jsonl(output.read_text().splitlines())
            self.assertEqual(row.battle_details.my_shields_used, 0)
            self.assertEqual(analyze_directory(root, league="ultra")["status"], "no_matching_battles")
            (root / "battles.csv").write_text(csv_text([record()]))
            (root / "nested/copy.csv").unlink()
            no_lead = analyze_directory(root)["groups"][0]
            self.assertEqual(no_lead["by_my_lead_vs_opponent_lead"], [])

    def test_directory_conflicts_are_not_hidden_by_filters(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "a.csv").write_text(csv_text([record()]))
            (root / "b.csv").write_text(csv_text([record(result="W")]))
            with self.assertRaisesRegex(ValueError, "Conflicting duplicate"):
                analyze_directory(root, league="ultra")

    def test_malformed_battle_csv_fails_instead_of_silently_skipping(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "bad.csv").write_text("battle_id,result\na,W\n")
            with self.assertRaisesRegex(ValueError, "bad.csv"):
                analyze_directory(root)

    def test_unreviewed_blank_cup_and_mixed_casing_do_not_create_scopes_or_duplicates(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "battles.csv").write_text(csv_text([
                record("a"), record("b", cup="mega  edition"), record("a"),
                record("unreviewed", cup="", reviewed="False")]))
            report = analyze_directory(root)
            self.assertEqual(report["battles"], 2)
            self.assertEqual(report["duplicate_rows_ignored"], 1)


if __name__ == "__main__":
    unittest.main()

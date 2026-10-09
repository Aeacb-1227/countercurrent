import json
import tempfile
import unittest
from pathlib import Path

from countercurrent.cli import run


class CLITests(unittest.TestCase):
    def test_explicit_quagsire_ivs(self):
        output=run(["stats","quagsire","--ivs","6/14/13"])
        self.assertEqual(output["input_ivs"],(6,14,13))
        self.assertIsNotNone(output["best_cp_legal_stats"])
        self.assertLessEqual(output["best_cp_legal_stats"]["cp"],1500)
        self.assertEqual(output["user_ownership"],"unknown (not inferred)")

    def test_released_flag_not_independent_availability(self):
        out=run(["moves","pecharunt"])
        self.assertIs(out["source_release_flag"],False)
        self.assertIn("NOT",out["game_availability"])
        self.assertGreater(out["distinct_source_declared_move_sets"],0)

    def test_legacy_and_elite_visible_in_moves_catalog(self):
        out=run(["moves","melmetal"])
        self.assertIn("DOUBLE_IRON_BASH",out["elite_moves"])
        self.assertEqual(out["distinct_source_declared_move_sets"],21)

    def test_iv_sweep_with_floor(self):
        out=run(["ivs","cramorant","--min-ivs","10/10/10","--top","3"])
        self.assertEqual(out["examined_spreads"],216)
        self.assertEqual(len(out["top_stat_products"]),3)

    def test_unobtainable_reference_is_flagged(self):
        out=run(["stats","darkrai","--ivs","0/0/0"])
        self.assertTrue(out["source_reference_below_level_floor"])
        if out["best_cp_legal_stats"] is not None:
            self.assertGreaterEqual(out["best_cp_legal_stats"]["level"],out["source_level_floor"])

    def test_observations_cli_does_not_invent_backline(self):
        battle={
            "source":"example","battle_id":"1","observed_date":"2026-10-08",
            "source_kind":"firsthand","format_id":"great-mega","league":"great",
            "rating":2050, "opponent_lead":"ninetales",
            "opponent_backline":[None,None]
        }
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"battles.jsonl"
            path.write_text(json.dumps(battle)+"\n")
            out=run(["meta","--input",str(path),"--format-id","great-mega",
                     "--league","great","--source-kind","firsthand",
                     "--as-of","2026-10-09","--rating-min","2000",
                     "--rating-max","2200"])
        self.assertEqual(out["known_leads"],1)
        self.assertEqual(out["lead_rates"][0]["species_id"],"ninetales")
        self.assertIn("sample",out["evidence_class"])

    def test_import_reviewed_log_without_inventing_backline(self):
        with tempfile.TemporaryDirectory() as folder:
            src=Path(folder)/"log.csv"
            dst=Path(folder)/"observations.jsonl"
            src.write_text("battle_id,date_time_local,league,cup,elo_before,opp_lead,opp_second,opp_third,result,reviewed,video_file_ref\n"
                "battle_a,2026-10-08 14:57,Great League,Mega Edition,,Morpeko,,,L,True,\n")
            status=run(["import-owner-log","--input",str(src),"--format-id","great-mega",
                        "--cup","Mega Edition","--output",str(dst)])
            self.assertEqual(status["reviewed_battles"],1)
            obs=json.loads(dst.read_text().strip())
            self.assertEqual(obs["source_kind"],"self_report")
            self.assertEqual(obs["opponent_backline"],[None,None])
            with self.assertRaises(ValueError):
                run(["import-owner-log","--input",str(src),"--format-id","great-mega",
                     "--cup","Mega Edition","--output",str(dst)])

    def test_shield_evaluation_cli_abstains_on_single_event(self):
        with tempfile.TemporaryDirectory() as folder:
            src=Path(folder)/"shield.jsonl"
            src.write_text(json.dumps({
                "source":"recording", "battle_id":"a", "event_id":"1",
                "date":"2026-10-08", "format_id":"great-mega", "league":"great",
                "source_kind":"firsthand", "role":"opponent",
                "defender":"cramorant", "attacker":"altaria",
                "shields_available":1,"action":"shield"
            })+"\n")
            out=run(["evaluate-shields","--input",str(src),"--format-id","great-mega",
                     "--league","great","--source-kind","firsthand","--role","opponent",
                     "--as-of","2026-10-09"])
            self.assertEqual(out["status"],"insufficient_evidence")
            self.assertIsNone(out["prediction_metrics"])

    def test_action_evaluation_cli_abstains_without_opportunities(self):
        with tempfile.TemporaryDirectory() as folder:
            source=Path(folder)/"opportunities.jsonl"
            source.write_text("")
            out=run(["evaluate-actions","--input",str(source),
                     "--format-id","great-mega","--league","great",
                     "--source-kind","firsthand","--role","opponent",
                     "--kind","switch_timing","--as-of","2026-10-09"])
            self.assertEqual(out["validation"]["status"],"insufficient_evidence")

    def test_backline_cli_does_not_impute_unseen_species(self):
        with tempfile.TemporaryDirectory() as folder:
            source=Path(folder)/"teams.jsonl"
            battle={
                "source":"video","battle_id":"1","observed_date":"2026-10-08",
                "format_id":"great-mega","league":"great","source_kind":"firsthand",
                "opponent_lead":"morpeko","opponent_backline":["altaria",None]
            }
            source.write_text(json.dumps(battle)+"\n")
            out=run(["observed-backlines","--input",str(source),
                 "--format-id","great-mega","--league","great",
                 "--source-kind","firsthand","--lead","morpeko","--as-of","2026-10-09"])
            self.assertEqual(out["battles_with_lead"],1)
            self.assertEqual(out["status"],"insufficient_evidence")
            self.assertEqual(out["complete_backlines"],0)
            self.assertEqual(out["candidate_cooccurrences"],[])

    def test_cast_cli_abstains_without_real_coverage(self):
        with tempfile.TemporaryDirectory() as folder:
            source=Path(folder)/"casts.jsonl"
            source.write_text("")
            result=run(["evaluate-casts","--input",str(source),
                        "--format-id","great-mega","--league","great",
                        "--source-kind","firsthand","--role","opponent",
                        "--species","cramorant","--as-of","2026-10-09"])
            self.assertEqual(result["selected_casts"],0)
            self.assertEqual(result["validation"]["status"],"insufficient_evidence")

    def test_iv_threshold_cli_uses_mirror_and_rival_scenarios(self):
        out=run(["compare-ivs","cramorant","--opponent","melmetal",
                 "--ivs","13/12/10","--focal-fast","PECK","--top","5"])
        self.assertEqual(out["focal_iv_spreads_checked"],4096)
        self.assertEqual(set(x["species_id"] for x in out["opponent_scenarios"]),
                         {"cramorant","melmetal"})
        self.assertTrue(any(tuple(x["stats"]["ivs"])==(13,12,10)
                            for x in out["selected_profiles"]))

    def test_private_roster_cli_set_and_reconcile(self):
        with tempfile.TemporaryDirectory() as folder:
            roster=Path(folder)/"roster.json"
            set_out=run(["roster-set","--roster",str(roster),
                         "--species","melmetal","--ownership","owned_confirmed",
                         "--build-status","built_confirmed","--fast-move","THUNDER_SHOCK",
                         "--charged","DOUBLE_IRON_BASH",
                         "--verification","user_confirmed"])
            self.assertEqual(set_out["status"],"stored_locally")
            check=run(["roster-verify","--roster",str(roster),"--species","melmetal"])
            self.assertIn("DOUBLE_IRON_BASH",check["reported_moves"]["source_elite_moves"])
            candidates=Path(folder)/"ranked.json"
            candidates.write_text(json.dumps([{"species_id":"cramorant"},
                                               {"species_id":"melmetal"}]))
            queue=run(["build-priorities","--roster",str(roster),
                       "--candidates",str(candidates)])
            self.assertEqual(queue["all_candidates_unbiased_order"][0]["species_id"],"cramorant")
            self.assertEqual(queue["all_candidates_unbiased_order"][1]["readiness_action"],"already_built")

    def test_roster_cli_does_not_assume_new_species_owned(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError,"explicit ownership"):
                run(["roster-set","--roster",str(Path(folder)/"roster.json"),
                     "--species","altaria"])

    def test_missing_species_not_silently_substituted(self):
        with self.assertRaisesRegex(ValueError,"not in pinned source"):
            run(["moves","fictional_species_name"])


if __name__=="__main__":
    unittest.main()

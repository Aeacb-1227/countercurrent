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

    def test_missing_species_not_silently_substituted(self):
        with self.assertRaisesRegex(ValueError,"not in pinned source"):
            run(["moves","fictional_species_name"])


if __name__=="__main__":
    unittest.main()

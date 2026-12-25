import unittest

from countercurrent.battle_log_diagnostics import diagnose_log
from countercurrent.catalog import Catalog
from countercurrent.pasted_battle_log import parse_pasted_log
from countercurrent.season_overlay import DAYDREAM_DESTINATIONS


MESSY = """
Team: Azumarill, Altaria, Skarmory
Lead: Azumarill
Page 1
1. Jellicent, Drapion, Azumarill L gl
2) Altaria / Skarmory / Azumarill win
W: Umbreon, ?, Wigglytuff
loss Medicham Altaria Skarmory lagged
Azumarill Altaria Skarmory W
WWL
-2183
"""


class PastedBattleLogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned(season=DAYDREAM_DESTINATIONS)

    def test_plain_text_lag_win_loss_and_compact_page(self):
        log = parse_pasted_log(MESSY, catalog=self.catalog)
        self.assertEqual(log.team, ("Azumarill", "Altaria", "Skarmory"))
        self.assertEqual(log.lead, "Azumarill")
        self.assertEqual(log.battles[0].result, "L")
        self.assertTrue(log.battles[0].lag)
        self.assertEqual(log.battles[0].opponents, ("Jellicent", "Drapion", "Azumarill"))
        self.assertEqual(log.battles[1].result, "W")
        self.assertEqual(log.battles[2].opponents[1], None)
        self.assertEqual(log.battles[3].result, "L")
        self.assertTrue(log.battles[3].lag)
        self.assertEqual(log.battles[4].opponents, ("azumarill", "altaria", "skarmory"))
        self.assertEqual([b.result for b in log.battles[-3:]], ["W", "W", "L"])
        self.assertEqual(log.ratings_after_set, [2183])

    def test_csv_and_json_inputs(self):
        csv_log = parse_pasted_log(
            "result,opp_lead,opp_second,opp_third,lag,my_lead\n"
            "win,Azumarill,Altaria,Skarmory,,Azumarill\n"
            "L,Jellicent,Drapion,Azumarill,gl,Azumarill\n",
            catalog=self.catalog)
        self.assertEqual(csv_log.source_kind, "csv")
        self.assertEqual(csv_log.battles[0].result, "W")
        self.assertTrue(csv_log.battles[1].lag)
        json_log = parse_pasted_log(
            '[{"result":"won","opponents":["azu","jelli","skarm"]},'
            '{"result":"loss","opp_lead":"Medicham","lag":true}]',
            catalog=self.catalog)
        self.assertEqual(json_log.source_kind, "json")
        self.assertEqual(json_log.battles[1].result, "L")
        self.assertTrue(json_log.battles[1].lag)

    def test_hundred_battle_compact_markers(self):
        marks = ("WWLWL" * 20)
        log = parse_pasted_log("Battles 1-100\n" + marks, catalog=self.catalog)
        self.assertEqual(len(log.battles), 100)
        self.assertEqual(sum(b.result == "W" for b in log.battles), 60)

    def test_gl_is_lag_not_a_species(self):
        report = diagnose_log("Jellicent, Drapion, Azumarill L gl\nAltaria, Skarmory, Azumarill W\n",
                              catalog=self.catalog)
        self.assertEqual(report["lag"]["losses"], 1)
        self.assertEqual(report["overall"]["losses"], 1)
        self.assertEqual(report["clean"]["losses"], 0)
        self.assertNotIn("gl", report["observed_opponent_frequencies"])


class DiagnosticVerdictTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned(season=DAYDREAM_DESTINATIONS)

    def test_tiny_sample_holds_after_bad_then_mixed_sets(self):
        lines = ["Team: Azumarill, Altaria, Skarmory", "Lead: Azumarill"]
        lines += ["Jellicent, Drapion, Azumarill L"] * 5
        lines += ["Altaria, Skarmory, Azumarill W", "Altaria, Skarmory, Azumarill W",
                  "Jellicent, Drapion, Azumarill L", "Jellicent, Drapion, Azumarill L",
                  "Jellicent, Drapion, Azumarill L"]
        report = diagnose_log("\n".join(lines), catalog=self.catalog)
        self.assertEqual(report["recommendation"]["action"], "hold")
        self.assertTrue(report["clean"]["variance_flag"])
        self.assertIn("hold", report["recommendation"]["headline"].casefold())

    def test_lag_separated_hold(self):
        lines = ["Team: Azumarill, Altaria, Skarmory", "Lead: Azumarill"]
        lines += ["Altaria, Skarmory, Azumarill W"] * 12
        lines += ["Jellicent, Drapion, Azumarill L gl"] * 4
        report = diagnose_log("\n".join(lines), catalog=self.catalog)
        self.assertGreater(report["clean"]["win_rate"], report["overall"]["win_rate"])
        self.assertEqual(report["recommendation"]["action"], "hold")
        self.assertIn("lag", report["recommendation"]["headline"].casefold())

    def test_reorder_lead_when_another_member_leads_better(self):
        lines = ["Team: Azumarill, Altaria, Skarmory"]
        lines += ["Lead: Azumarill"] + ["Jellicent, Drapion, Skarmory L"] * 6
        lines += ["Lead: Altaria"] + ["Umbreon, Wigglytuff, Azumarill W"] * 6
        lines += ["Lead: Altaria"] + ["Medicham, Altaria, Skarmory W"] * 10
        lines += ["Lead: Azumarill"]
        report = diagnose_log("\n".join(lines), team=["Azumarill", "Altaria", "Skarmory"],
                              lead="Azumarill", catalog=self.catalog)
        self.assertGreaterEqual(report["clean"]["decisive_battles"], 20)
        self.assertEqual(report["recommendation"]["action"], "reorder_lead")
        self.assertEqual(report["recommendation"]["suggested_lead"], "altaria")
        self.assertTrue(report["lead_alignment"]["available"])

    def test_core_breakers_and_flex_recommendation_on_large_losing_sample(self):
        lines = ["Team: Azumarill, Altaria, Skarmory", "Lead: Azumarill"]
        lines += ["Jellicent, Drapion, Skarmory L"] * 14
        lines += ["Altaria, Skarmory, Wigglytuff W"] * 6
        report = diagnose_log("\n".join(lines), catalog=self.catalog)
        self.assertIn("jellicent", {row["species"] for row in report["core_breakers"]})
        self.assertEqual(report["recommendation"]["action"], "swap_flex")
        self.assertTrue(report["top_opposing_leads"])

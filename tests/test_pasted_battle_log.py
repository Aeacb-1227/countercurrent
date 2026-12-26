import unittest

from countercurrent.battle_log_diagnostics import diagnose_log
from countercurrent.catalog import Catalog
from countercurrent.pasted_battle_log import parse_pasted_log
from countercurrent.season_overlay import DAYDREAM_DESTINATIONS


MESSY = """
Team: Azumarill, Altaria, Skarmory
Lead: Azumarill
Page 1
1. Jellicent, Drapion, Azumarill L lag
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
            "L,Jellicent,Drapion,Azumarill,lag,Azumarill\n",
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

    def test_natural_lag_notes_are_not_species_and_gl_is_not_assumed_lag(self):
        report = diagnose_log("Jellicent, Drapion, Azumarill L lag\nAltaria, Skarmory, Azumarill W\n",
                              catalog=self.catalog)
        self.assertEqual(report["lag"]["losses"], 1)
        self.assertEqual(report["overall"]["losses"], 1)
        self.assertEqual(report["clean"]["losses"], 0)
        self.assertNotIn("lag", report["observed_opponent_frequencies"])
        great_league = diagnose_log(
            "Jellicent, Drapion, Azumarill L gl\nGL Azumarill, Altaria, Skarmory W\n",
            catalog=self.catalog)
        self.assertEqual(great_league["lag"]["battles"], 0)
        self.assertEqual(great_league["battles_parsed"], 2)
        self.assertNotIn("gl", great_league["observed_opponent_frequencies"])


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
        self.assertEqual(report["recommendation"]["action"], "learn")
        self.assertTrue(report["clean"]["variance_flag"])
        self.assertFalse(report["recommendation"]["swap_flex"])
        self.assertEqual(report["pattern_profile"]["attribution"]["losses"]["unattributed"], 8)

    def test_lag_separated_hold(self):
        lines = ["Team: Azumarill, Altaria, Skarmory", "Lead: Azumarill"]
        lines += ["Altaria, Skarmory, Azumarill W"] * 12
        lines += ["Jellicent, Drapion, Azumarill L lag"] * 4
        report = diagnose_log("\n".join(lines), catalog=self.catalog)
        self.assertGreater(report["clean"]["win_rate"], report["overall"]["win_rate"])
        self.assertEqual(report["recommendation"]["action"], "learn")
        self.assertEqual(report["pattern_profile"]["attribution"]["losses"]["by_cause"]["lag"], 4)
        self.assertTrue(any("lag" in reason.casefold() for reason in report["recommendation"]["reasons"]))

    def test_reorder_lead_when_another_member_leads_better(self):
        lines = ["Team: Azumarill, Altaria, Skarmory"]
        lines += ["Lead: Azumarill"] + ["Jellicent, Drapion, Skarmory L"] * 6
        lines += ["Lead: Altaria"] + ["Umbreon, Wigglytuff, Azumarill W"] * 6
        lines += ["Lead: Altaria"] + ["Medicham, Altaria, Skarmory W"] * 10
        lines += ["Lead: Azumarill"]
        report = diagnose_log("\n".join(lines), team=["Azumarill", "Altaria", "Skarmory"],
                              lead="Azumarill", catalog=self.catalog)
        self.assertGreaterEqual(report["clean"]["decisive_battles"], 20)
        self.assertEqual(report["recommendation"]["action"], "learn")
        self.assertIsNone(report["recommendation"]["suggested_lead"])
        self.assertTrue(report["lead_alignment"]["available"])
        self.assertIn("do not prescribe a rebuild", " ".join(report["recommendation"]["reasons"]).casefold())

    def test_core_breakers_and_flex_recommendation_on_large_losing_sample(self):
        lines = ["Team: Azumarill, Altaria, Skarmory", "Lead: Azumarill"]
        lines += ["Jellicent, Drapion, Skarmory L"] * 14
        lines += ["Altaria, Skarmory, Wigglytuff W"] * 6
        report = diagnose_log("\n".join(lines), catalog=self.catalog)
        self.assertIn("jellicent", {row["species"] for row in report["core_breakers"]})
        self.assertEqual(report["recommendation"]["action"], "learn")
        self.assertFalse(report["recommendation"]["swap_flex"])
        self.assertTrue(report["top_opposing_leads"])
        self.assertTrue(report["pattern_profile"]["archetypes"])

    def test_empty_and_unreadable_pastes_do_not_invent_a_rebuild(self):
        for source in ("", "   ", "hello", "Team: Azumarill, Altaria, Skarmory\n"):
            report = diagnose_log(source, catalog=self.catalog)
            self.assertEqual(report["battles_parsed"], 0)
            self.assertIsNone(report["clean"]["win_rate"])
            self.assertEqual(report["clean"]["sample_status"], "no_decisive_results")
            self.assertEqual(report["recommendation"]["headline"], "No battles to learn from yet")
            self.assertNotIn("0-5", " ".join(report["recommendation"]["reasons"]))

    def test_lag_lines_are_kept_and_filler_words_are_not_opponents(self):
        log = parse_pasted_log(
            "Azumarill L, lag\n"
            "lost because of lag\n"
            "Azumarill, Altaria, Skarmory L due to lag\n"
            "lagged out vs Jellicent L\n"
            "Jellicent L (lag)\n",
            catalog=self.catalog)
        self.assertEqual(len(log.battles), 5)
        self.assertTrue(all(battle.lag for battle in log.battles))
        self.assertEqual(log.battles[0].opponents[0].casefold(), "azumarill")
        self.assertEqual(log.battles[1].opponents, (None, None, None))
        self.assertEqual(log.battles[2].opponents, ("Azumarill", "Altaria", "Skarmory"))
        self.assertEqual(log.battles[3].opponents[0].casefold(), "jellicent")
        self.assertNotIn("because", {slot for battle in log.battles for slot in battle.opponents})

    def test_comma_lag_line_is_not_mistaken_for_csv(self):
        log = parse_pasted_log("Azumarill L, lag\n", catalog=self.catalog)
        self.assertEqual(log.source_kind, "plain_text")
        self.assertEqual(len(log.battles), 1)
        self.assertEqual(log.battles[0].result, "L")
        self.assertTrue(log.battles[0].lag)

    def test_wilson_interval_is_defined_for_zero_and_perfect_records(self):
        from countercurrent.observations import _wilson
        self.assertEqual(_wilson(None, 4), (0.0, 1.0))
        low, high = _wilson(0.0, 5)
        self.assertEqual(low, 0.0)
        self.assertLess(high, 1.0)
        low, high = _wilson(1.0, 5)
        self.assertGreater(low, 0.0)
        self.assertEqual(high, 1.0)

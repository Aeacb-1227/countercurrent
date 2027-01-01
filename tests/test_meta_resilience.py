from pathlib import Path
import tempfile
import unittest

from countercurrent.cli import run
from countercurrent.meta_resilience import (
    find_cores, flex_swap, parse_roster_tokens, perturb_weights, score_core,
)
from countercurrent.pasted_battle_log import ForgivingNames
from countercurrent.catalog import Catalog
from countercurrent.box import SEASON


class MetaResilienceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned(season=SEASON)
        cls.names = ForgivingNames(cls.catalog)

    def test_perturbation_increases_spiked_species_weight(self):
        from countercurrent.experiments import parse_build, parse_team
        from countercurrent.meta_resilience import _kit_for
        from countercurrent.box import reference_kits
        kits = reference_kits("great")
        def team(*ids):
            return parse_team(self.catalog, [_kit_for(self.catalog, sid, kits).json() for sid in ids])
        panel = [(team("azumarill", "altaria", "skarmory"), 10),
                 (team("lanturn", "registeel", "medicham"), 10)]
        spiked = perturb_weights(panel, species="azumarill", spike=0.10)
        self.assertGreater(spiked[0], 10)
        self.assertEqual(spiked[1], 10)

    def test_flex_swap_ranks_candidates_and_writes_bench_guide(self):
        result = flex_swap(
            core=["azumarill", "altaria"], flex="skarmory", fmt="great",
            candidates=["skarmory", "lanturn", "registeel"],
            catalog=self.catalog, max_panel=2, max_candidates=3)
        self.assertEqual(result["status"], "flex_swap_recommendation")
        self.assertFalse(result["utility_is_ladder_win_rate"])
        self.assertGreaterEqual(len(result["candidates"]), 2)
        self.assertIn("downside_resilient_utility", result["candidates"][0])
        self.assertIn("worst_case_utility", result["candidates"][0])
        self.assertTrue(result["flex_bench"])
        self.assertIn("swap slot 3", result["flex_bench"][0]["guide"])
        self.assertNotIn("% modeled utility", result["flex_bench"][0]["guide"])
        self.assertIn("limits", result)
        self.assertTrue(any("Unresolved battles stay unresolved" in line for line in result["limits"]))
        self.assertGreaterEqual(len(result["candidates"][0]["scenarios"]), 3)
        baseline = result["candidates"][0]["baseline_utility"]
        worst = result["candidates"][0]["worst_case_utility"]
        self.assertLessEqual(worst, baseline + 1e-9)

    def test_log_frequencies_feed_flex_swap(self):
        log = "\n".join(["Jellicent, Drapion, Azumarill L"] * 4 + ["Altaria, Skarmory, Azumarill W"] * 2)
        result = flex_swap(
            core="azumarill,altaria", flex="skarmory", fmt="great", log=log,
            candidates=["skarmory", "lanturn"], catalog=self.catalog,
            max_panel=3, max_candidates=2)
        self.assertEqual(result["diagnostics"]["lag"]["battles"], 0)
        self.assertTrue(result["diagnostics"]["observed_opponent_frequencies"])
        self.assertIn(result["panel"]["source"],
                      {"blended_log_and_league", "pasted_log", "league_example"})

    def test_roster_filters_candidates_without_treating_unlisted_as_unowned_core(self):
        roster = parse_roster_tokens("lanturn, registeel, skarmory, azumarill, altaria",
                                     self.catalog, self.names)
        self.assertIn("lanturn", roster)
        result = flex_swap(
            core=["azumarill", "altaria"], flex="skarmory", fmt="great",
            roster=roster, catalog=self.catalog, max_panel=2, max_candidates=4)
        evaluated = set(result["candidate_pool"]["evaluated"])
        self.assertTrue(evaluated <= set(roster))
        self.assertIn(result["candidate_pool"]["source"], {"supplied_roster", "roster_hole_filler"})

    def test_score_core_and_find_cores_use_declared_pool(self):
        scored = score_core(core=["azumarill", "altaria"], fmt="great",
                            candidates=["skarmory", "lanturn"], catalog=self.catalog, max_panel=2)
        self.assertEqual(scored["status"], "meta_resilient_core_score")
        self.assertIsNotNone(scored["downside_resilient_utility"])
        found = find_cores(pool=["azumarill", "altaria", "skarmory", "lanturn"],
                           fmt="great", catalog=self.catalog, max_panel=2, max_pool=4)
        self.assertEqual(found["status"], "meta_resilient_core_finder")
        self.assertGreaterEqual(len(found["cores"]), 3)
        self.assertEqual(len(found["cores"][0]["core"]), 2)

    def test_cli_diagnose_without_flex_and_flex_swap(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "log.txt"
            path.write_text("Azumarill, Altaria, Skarmory W\nJellicent, Drapion, Azumarill L lag\n")
            report = run(["diagnose-battle-log", "--input", str(path),
                          "--team", "Azumarill,Altaria,Skarmory", "--no-flex"])
            self.assertEqual(report["status"], "battle_log_diagnostics")
            self.assertEqual(report["lag"]["losses"], 1)
            self.assertEqual(report["recommendation"]["action"], "learn")
            self.assertIsNone(report["flex"])
        swapped = run(["flex-swap", "--core", "azumarill,altaria", "--flex", "skarmory",
                       "--candidates", "skarmory,lanturn", "--format", "great"])
        self.assertEqual(swapped["status"], "flex_swap_recommendation")
        self.assertTrue(swapped["candidates"])

    def test_roster_hole_filler_keeps_a_non_default_fast_move(self):
        from unittest.mock import patch

        def fake_duel(_catalog, own, enemy, _cpms, _rules, _shields):
            if enemy.species_id != "melmetal":
                return "WW"
            if own.species_id in {"azumarill", "altaria"}:
                return "LL"
            # Spark is Lanturn's current PvPoke default. Water Gun is the non-default fast move.
            if own.species_id == "lanturn" and own.fast_move == "WATER_GUN":
                return "WW"
            return "LL"

        def fake_battle(_catalog, own, _opponent, *_args, **_kwargs):
            spark = any(member.species_id == "lanturn" and member.fast_move == "WATER_GUN" for member in own)
            return {"utility": 1.0 if spark else 0.0, "winner": "a" if spark else "b",
                    "status": "resolved", "reason": "faint", "events": []}

        roster = ["skarmory", "registeel", "medicham", "lanturn", "azumarill", "altaria"]
        with patch("countercurrent.meta_resilience.duel", side_effect=fake_duel), \
                patch("countercurrent.meta_resilience.battle_cell", side_effect=fake_battle):
            result = flex_swap(
                core=["azumarill", "altaria"], fmt="great", roster=roster,
                catalog=self.catalog, max_panel=1, max_candidates=1,
            )
        self.assertEqual(result["candidate_pool"]["source"], "roster_hole_filler")
        self.assertEqual(result["candidates"][0]["species"], "lanturn")
        self.assertEqual(result["candidates"][0]["fast_move"], "WATER_GUN")
        self.assertIn("alternate_moveset", result["candidates"][0]["tags"])
        self.assertTrue(result["discovery"]["lead_orders"])
        self.assertEqual(len(result["discovery"]["lead_orders"]), 3)

    def test_open_hole_filler_scans_past_the_panel_species(self):
        from unittest.mock import patch

        def fake_duel(_catalog, own, enemy, _cpms, _rules, _shields):
            if enemy.species_id != "melmetal":
                return "WW"
            if own.species_id in {"azumarill", "altaria"}:
                return "LL"
            if own.species_id == "lanturn" and own.fast_move == "WATER_GUN":
                return "WW"
            return "LL"

        def fake_battle(_catalog, own, _opponent, *_args, **_kwargs):
            spark = any(member.species_id == "lanturn" and member.fast_move == "WATER_GUN" for member in own)
            return {"utility": 1.0 if spark else 0.0, "winner": "a" if spark else "b",
                    "status": "resolved", "reason": "faint", "events": []}

        with patch("countercurrent.meta_resilience.duel", side_effect=fake_duel), \
                patch("countercurrent.meta_resilience.battle_cell", side_effect=fake_battle):
            result = flex_swap(
                core=["azumarill", "altaria"], fmt="great", catalog=self.catalog,
                max_panel=1, max_candidates=1, hole_fill_universe=["skarmory", "lanturn"],
            )
        self.assertEqual(result["candidate_pool"]["source"], "full_pool_hole_filler")
        self.assertEqual(result["candidates"][0]["fast_move"], "WATER_GUN")
        self.assertIn("alternate_moveset", result["candidates"][0]["tags"])

    def test_unresolved_battle_utility_is_not_replaced_with_one_half(self):
        from countercurrent.meta_resilience import BattleBook
        from countercurrent.box import CAP, reference_kits
        from countercurrent.catalog import load_reference_cpm
        from countercurrent.experiments import parse_team
        from countercurrent.meta_resilience import _kit_for, _rules
        from unittest.mock import patch

        kits = reference_kits("great")
        rules = _rules("great", self.catalog)
        book = BattleBook(self.catalog, load_reference_cpm(), rules)
        own = parse_team(self.catalog, [_kit_for(self.catalog, sid, kits).json()
                                        for sid in ("azumarill", "altaria", "skarmory")])
        opponent = parse_team(self.catalog, [_kit_for(self.catalog, sid, kits).json()
                                             for sid in ("lanturn", "registeel", "medicham")])
        with patch("countercurrent.meta_resilience.battle_cell", return_value={"utility": None}):
            self.assertIsNone(book.utility(own, opponent))
            rate, rows = book.weighted(own, [(opponent, 1)])
        self.assertIsNone(rate)
        self.assertTrue(rows[0]["unresolved"])
        self.assertIsNone(rows[0]["utility"])

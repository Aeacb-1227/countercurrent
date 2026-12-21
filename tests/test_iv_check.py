"""Regression coverage for the individual PvP IV report."""

import json
import math
import subprocess
import sys
import unittest

from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.iv_check import iv_check


class IVCheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def test_uncapped_rank_endpoints_and_best_buddy_ceiling(self):
        hundo = iv_check(self.catalog, "venusaur", (15, 15, 15), cp_cap=None, best_buddy=True)
        for key, level, cp in (("level_50", 50, 3075), ("level_51", 51, 3112)):
            with self.subTest(level=level):
                rank = hundo[key]
                self.assertEqual((rank["rank"], rank["examined_spreads"], rank["feasible_spreads"]),
                                 (1, 4096, 4096))
                self.assertEqual((rank["best"]["level"], rank["best"]["cp"]), (level, cp))
                self.assertEqual(rank["best"]["requires_best_buddy"], level == 51)
        nundo = iv_check(self.catalog, "pidgeot", (0, 0, 0), cp_cap=None)
        self.assertEqual(nundo["level_50"]["rank"], 4096)
        self.assertNotIn("level_51", nundo)

    def test_best_buddy_can_change_rank_and_use_a_half_level(self):
        report = iv_check(self.catalog, "lickitung", (7, 15, 15), best_buddy=True)
        regular, buddy = report["level_50"], report["level_51"]
        self.assertEqual((regular["rank"], regular["best"]["level"], regular["best"]["cp"]),
                         (2, 50, 1491))
        self.assertEqual((buddy["rank"], buddy["best"]["level"], buddy["best"]["cp"]),
                         (1, 50.5, 1500))
        self.assertTrue(buddy["best"]["requires_best_buddy"])

    def test_cp_uses_unrounded_stamina_but_stat_product_uses_battle_hp(self):
        report = iv_check(self.catalog, "pidgeot", (0, 0, 0), cp_cap=1308, level=25.5)
        stats = report["specimen"]
        raw_hp = self.catalog.species["pidgeot"]["baseStats"]["hp"] * load_reference_cpm()[49]
        atk, defense = stats["attack"], stats["defense"]
        self.assertEqual(math.floor(atk * math.sqrt(defense * raw_hp) / 10), 1309)
        self.assertEqual(math.floor(atk * math.sqrt(defense * stats["hp"]) / 10), 1306)
        self.assertEqual((stats["cp"], stats["hp"]), (1309, 131))
        self.assertEqual(stats["stat_product"], atk * defense * 131)
        self.assertTrue(stats["exceeds_cp_cap"])
        self.assertEqual(report["level_50"]["best"]["level"], 25)

    def test_custom_cap_can_exclude_some_or_all_spreads(self):
        partial = iv_check(self.catalog, "venusaur", (15, 15, 15), cp_cap=34)["level_50"]
        self.assertGreater(partial["feasible_spreads"], 0)
        self.assertLess(partial["feasible_spreads"], 4096)
        self.assertIsNone(partial["rank"])
        self.assertIsNone(partial["best"])
        empty = iv_check(self.catalog, "venusaur", (0, 0, 0), cp_cap=10)["level_50"]
        self.assertEqual((empty["examined_spreads"], empty["feasible_spreads"]), (4096, 0))

    def test_mega_base_cp_is_evaluated_at_the_reported_level(self):
        report = iv_check(self.catalog, "sableye_mega", (15, 15, 15), level=50)
        self.assertEqual(report["base_form_id"], "sableye")
        specimen = report["specimen"]
        self.assertEqual((specimen["cp"], specimen["base_form_cp"]), (2196, 1668))
        self.assertTrue(specimen["base_form_exceeds_cp_cap"])
        self.assertIn("base_form_warning", specimen)
        best = report["level_50"]["best"]
        self.assertEqual((best["cp"], best["base_form_cp"]), (1498, 1138))
        self.assertFalse(best["base_form_exceeds_cp_cap"])
        self.assertNotIn("base_form_warning", best)
        self.assertEqual(iv_check(self.catalog, "kyogre_primal", (15, 15, 15))["base_form_id"],
                         "kyogre")

    def test_move_access_flags_cover_elite_ordinary_and_restricted_moves(self):
        pidgeot = iv_check(self.catalog, "pidgeot", (0, 0, 0), fast_move="GUST")
        fast = pidgeot["move_access"]["requested"][0]
        self.assertIs(fast["elite_tm_required"], True)
        self.assertEqual(fast["elite_tm_type"], "fast")

        venusaur = iv_check(self.catalog, "venusaur", (0, 0, 0),
                            charged_moves=("FRENZY_PLANT", "SLUDGE_BOMB"))
        access = venusaur["move_access"]
        elite, ordinary = access["requested"]
        self.assertIs(elite["elite_tm_required"], True)
        self.assertEqual(elite["elite_tm_type"], "charged")
        self.assertIn(elite, access["source_elite_moves"])
        self.assertIs(ordinary["elite_tm_required"], False)
        self.assertIsNone(ordinary["elite_tm_type"])
        self.assertFalse(elite["current_obtainability_verified"])

        purified = iv_check(self.catalog, "sableye_mega_purified", (2, 2, 2),
                            charged_moves=("RETURN",))
        self.assertEqual(purified["base_form_id"], "sableye_purified")
        retained = purified["move_access"]["requested"][0]
        self.assertIsNone(retained["elite_tm_required"])
        self.assertIn("purification_retained_move", retained["access_classes"])

    def test_invalid_inputs(self):
        for species, ivs, options, message in (
            ("missing", (1, 2, 3), {}, "Unknown catalog species"),
            ("pidgeot", (16, 2, 3), {}, "IV"),
            ("pidgeot", (1, 2, 3), {"cp_cap": 9}, "CP cap"),
            ("pidgeot", (1, 2, 3), {"level": 50.5}, "L50/L51 ceiling"),
            ("pidgeot", (1, 2, 3), {"fast_move": "BRAVE_BIRD"}, "fast move pool"),
        ):
            with self.subTest(options=options, species=species, ivs=ivs):
                with self.assertRaisesRegex(ValueError, message):
                    iv_check(self.catalog, species, ivs, **options)


class IVCheckCLITests(unittest.TestCase):
    def run_cli(self, module, *args):
        return subprocess.run([sys.executable, "-m", module, "iv-check", "pidgeot",
                               "--ivs", "0/0/0", *args], capture_output=True, text=True)

    def test_both_entry_points_emit_json(self):
        for module, args, expected_cap in (
            ("countercurrent", ("--league", "master", "--best-buddy"), None),
            ("countercurrent.cli", ("--cap", "2345", "--fast-move", "GUST"), 2345),
        ):
            with self.subTest(module=module):
                proc = self.run_cli(module, *args)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                report = json.loads(proc.stdout)
                self.assertEqual(report["ivs"], [0, 0, 0])
                self.assertEqual(report["cp_cap"], expected_cap)
                self.assertEqual("level_51" in report, "--best-buddy" in args)

    def test_league_and_custom_cap_are_mutually_exclusive(self):
        proc = self.run_cli("countercurrent", "--league", "great", "--cap", "900")
        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertIn("not allowed with argument", proc.stderr)

import unittest
from pathlib import Path

from countercurrent.catalog import Catalog, best_legal_level, load_reference_cpm
from countercurrent.cup_config import load_cup
from countercurrent.laic_walrein_movesets import OWNERS, walrein_variants

ROOT_CUP = Path(__file__).resolve().parents[1] / "data" / "cups" / "2026-go-laic.json"


class WalreinMovesetTests(unittest.TestCase):
    def test_pairs_come_from_the_game_master_and_skip_frustration(self):
        variants = walrein_variants(Catalog.pinned())
        self.assertEqual(len(variants), 18)
        fast = {move for move, _pair in variants}
        self.assertEqual(fast, {"FROST_BREATH", "POWDER_SNOW", "WATERFALL"})
        charged = {move for _fast, pair in variants for move in pair}
        self.assertEqual(charged, {"BLIZZARD", "EARTHQUAKE", "ICICLE_SPEAR", "WATER_PULSE"})

    def test_supplied_walrein_ivs_reach_level_21_5_at_the_cap(self):
        catalog = Catalog.pinned()
        cup = load_cup(ROOT_CUP)
        stats = best_legal_level(
            catalog.species["walrein_shadow"], OWNERS["walrein_shadow"], load_reference_cpm(),
            cp_cap=cup.cp_cap, max_level=cup.max_level,
        )
        self.assertEqual(stats.level, 21.5)
        self.assertEqual(stats.cp, 1500)
        self.assertEqual(stats.ivs, (2, 7, 5))


if __name__ == "__main__":
    unittest.main()

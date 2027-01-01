"""Regression checks for the 1v1 screening bugs found against PvPoke."""
import unittest

from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.experiments import parse_build
from countercurrent.iv_analysis import iv_options
from countercurrent.lead_duel import duel
from countercurrent.rulesets import ruleset_preflight


class DuelParityFixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned(season="daydream-destinations")
        cls.cpms = load_reference_cpm()
        cls.rules = ruleset_preflight(
            {"format_id": "great-mega-hypothesis", "ruleset_id": "mega_great_1500_v1"},
            catalog=cls.catalog,
        )

    def _rank1(self, species_id, fast, charged):
        best = iv_options(
            self.catalog.species[species_id], self.cpms, cp_cap=1500, max_level=51, top_n=1,
        ).top_stat_product
        return parse_build(self.catalog, {
            "species_id": species_id, "fast_move": fast, "charged_moves": charged,
            "ivs": list(best.ivs), "level": best.level,
        })

    def test_clodsire_throws_earthquake_and_beats_skeledirge_at_one_shield(self):
        skeledirge = self._rank1("skeledirge", "INCINERATE", ["TORCH_SONG", "SHADOW_BALL"])
        clodsire = self._rank1("clodsire", "POISON_STING", ["EARTHQUAKE", "STONE_EDGE"])
        # PvPoke bait-off result for these rank-1 spreads: Clodsire wins.
        self.assertEqual(duel(self.catalog, skeledirge, clodsire, self.cpms, self.rules, 1), "LL")

    def test_marowak_beats_tinkaton_at_one_shield(self):
        tinkaton = self._rank1("tinkaton", "FAIRY_WIND", ["GIGATON_HAMMER", "BULLDOZE"])
        marowak = self._rank1("marowak", "MUD_SLAP", ["BONE_CLUB", "ROCK_SLIDE"])
        self.assertEqual(duel(self.catalog, tinkaton, marowak, self.cpms, self.rules, 1), "LL")


if __name__ == "__main__":
    unittest.main()

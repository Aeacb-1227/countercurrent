import unittest

from countercurrent.catalog import Catalog, battle_stats, best_legal_level, load_reference_cpm
from countercurrent.iv_analysis import iv_options, relative_stat_product


class IVAnalysisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog=Catalog.pinned()
        cls.cpms=load_reference_cpm()

    def test_cached_iv_summary_matches_full_recalculation(self):
        from countercurrent.stat_precompute import StatCache
        from tempfile import TemporaryDirectory
        from pathlib import Path
        species=self.catalog.species["cramorant"]
        with TemporaryDirectory() as tmp:
            cache=StatCache(Path(tmp)/"stats.sqlite3")
            baseline=iv_options(species,self.cpms,cp_cap=1500,
                                min_ivs=(10,10,10),top_n=5)
            cached=iv_options(species,self.cpms,cp_cap=1500,
                              min_ivs=(10,10,10),top_n=5,stat_cache=cache)
            repeated=iv_options(species,self.cpms,cp_cap=1500,
                                min_ivs=(10,10,10),top_n=5,stat_cache=cache)
            self.assertEqual(baseline,cached)
            self.assertEqual(baseline,repeated)

    def test_all_4096_spreads_considered_without_roster_filter(self):
        species=self.catalog.species["cramorant"]
        result=iv_options(species,self.cpms)
        self.assertEqual(result.examined,4096)
        self.assertEqual(result.eligible,4096)
        self.assertTrue(0 < len(result.top_n_by_stat_product) <= 10)
        self.assertEqual(result.top_n_by_stat_product[0],result.top_stat_product)
        self.assertLessEqual(result.top_stat_product.cp,1500)

    def test_explicit_iv_floor_changes_search_space(self):
        p=self.catalog.species["cramorant"]
        a=iv_options(p,self.cpms,min_ivs=(10,10,10),top_n=2)
        self.assertEqual(a.examined,6*6*6)
        self.assertEqual(len(a.top_n_by_stat_product),2)
        self.assertTrue(all(x>=10 for x in a.top_stat_product.ivs))

    def test_reference_below_floor_never_makes_actual_candidate_below_floor(self):
        species=self.catalog.species["darkrai"]
        self.assertEqual(species["defaultIVs"]["cp1500"][0],1)
        self.assertGreater(species["levelFloor"],1)
        summary=iv_options(species,self.cpms)
        self.assertEqual(summary.examined,4096)
        self.assertGreater(summary.eligible,0)
        self.assertIsNotNone(summary.top_stat_product)
        self.assertGreaterEqual(summary.top_stat_product.level,species["levelFloor"])
        self.assertTrue(all(x.level >= species["levelFloor"] for x in summary.top_n_by_stat_product))

    def test_binary_search_equal_to_exhaustive_linear_scan(self):
        for name in ("cramorant","altaria","quagsire","melmetal","shuckle","darkrai"):
            p=self.catalog.species[name]
            for iv in ((0,0,0),(6,14,13),(10,10,10),(15,15,15)):
                expected=None
                low=round((float(p.get("levelFloor",1))-1)*2)
                for i in range(98,low-1,-1):
                    value=battle_stats(p,iv,1+i/2,self.cpms)
                    if value.cp <= 1500:
                        expected=value
                        break
                actual=best_legal_level(p,iv,self.cpms)
                self.assertEqual(actual,expected,(name,iv))

    def test_shedinja_hp_uses_level_and_stamina_iv_not_constant_ten(self):
        # GO's 10 HP is a minimum, not a constant species-specific cap.
        # A 15-Stamina-IV level-50 Shedinja has 13 HP according to
        # level-50 tables and independent player-observed screenshots.
        species = self.catalog.species["shedinja"]
        self.assertEqual(species["dex"], 292)
        low = battle_stats(species, (15, 15, 15), 1, self.cpms)
        high = battle_stats(species, (15, 15, 15), 50, self.cpms)
        self.assertEqual(low.hp, 10)
        self.assertEqual(high.hp, 13)
        self.assertEqual(high.hp, max(10, int((1 + 15) * self.cpms[98])))
        # The IV optimizer consumes the same level-dependent HP.
        best = best_legal_level(species, (15, 15, 15), self.cpms, cp_cap=1500)
        self.assertEqual(best.hp, 13)

    def test_stat_product_ratio_only_within_same_species(self):
        p=self.catalog.species["cramorant"]
        a=iv_options(p,self.cpms,top_n=1)
        self.assertAlmostEqual(relative_stat_product(a.top_stat_product,a.top_stat_product),100)
        alt=iv_options(self.catalog.species["altaria"],self.cpms,top_n=1)
        with self.assertRaises(ValueError):
            relative_stat_product(a.top_stat_product,alt.top_stat_product)


if __name__=="__main__":
    unittest.main()

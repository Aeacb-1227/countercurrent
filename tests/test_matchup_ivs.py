import unittest
from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.matchup_ivs import (
    all_spreads, opponent_scenarios, static_matchup, compare_ivs
)


class MatchupAwareIVTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog=Catalog.pinned()
        cls.cpms=load_reference_cpm()

    def test_cached_matchup_scenarios_identical_to_uncached(self):
        from countercurrent.stat_precompute import StatCache
        from pathlib import Path
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as tmp:
            cache=StatCache(Path(tmp)/"stats.sqlite3")
            original=compare_ivs(self.catalog,"cramorant",
                                 opponents=("melmetal",),top_n=4,
                                 selected_ivs=((15,15,15),))
            cached=compare_ivs(self.catalog,"cramorant",
                               opponents=("melmetal",),top_n=4,
                               selected_ivs=((15,15,15),),stat_cache=cache)
            self.assertEqual(original,cached)
            self.assertEqual(original,compare_ivs(
                self.catalog,"cramorant",opponents=("melmetal",),top_n=4,
                selected_ivs=((15,15,15),),stat_cache=cache))

    def test_all_spreads_compared_not_just_top_ranked(self):
        data=compare_ivs(self.catalog,"cramorant",opponents=("melmetal",),top_n=200)
        self.assertEqual(data["focal_iv_spreads_checked"],4096)
        self.assertEqual(data["reference_spread"]["species_id"],"cramorant")
        self.assertIn("max_attack",{
            reason for row in data["selected_profiles"] for reason in row["reason_codes"]
        }|{reason for row in data["selected_profiles"] for reason in row["reason_codes"]})
        self.assertIn("No charge timing",data["warning"])

    def test_cmp_mirror_is_exact_full_attack_not_iv_or_integer_display(self):
        p=self.catalog.species["cramorant"]
        spreads=all_spreads(p,self.cpms)
        highest=max(spreads,key=lambda x:x.attack)
        lowest=min(spreads,key=lambda x:x.attack)
        self.assertGreater(highest.attack,lowest.attack)
        x=static_matchup(highest,p,lowest,p,catalog=self.catalog,
                         focal_fast="PECK",opponent_fast="PECK")
        y=static_matchup(lowest,p,highest,p,catalog=self.catalog,
                         focal_fast="PECK",opponent_fast="PECK")
        self.assertEqual(x["cmp"],1)
        self.assertEqual(y["cmp"],-1)

    def test_damage_and_survival_integer_outputs(self):
        p=self.catalog.species["cramorant"]
        q=self.catalog.species["melmetal"]
        one=all_spreads(p,self.cpms)[0]
        other=all_spreads(q,self.cpms)[0]
        result=static_matchup(one,p,other,q,catalog=self.catalog,
                              focal_fast="PECK",opponent_fast="THUNDER_SHOCK")
        self.assertGreaterEqual(result["outgoing_fast_damage"],1)
        self.assertGreaterEqual(result["incoming_fast_damage"],1)
        self.assertIsInstance(result["fast_hits_to_faint_self"],int)
        self.assertIsInstance(result["fast_hits_to_faint_opponent"],int)

    def test_source_iv_opponent_scenarios_not_mislabeled_average(self):
        scenarios=opponent_scenarios(self.catalog.species["cramorant"],self.cpms)
        tags={x.profile for x in scenarios}
        self.assertIn("best_stat_product",tags)
        self.assertIn("max_attack",tags)
        self.assertIn("max_defense",tags)
        self.assertIn("max_hp",tags)
        self.assertNotIn("average_opponent",tags)

    def test_unavailable_focal_iv_rejected(self):
        with self.assertRaisesRegex(ValueError,"Selected IVs not feasible"):
            compare_ivs(self.catalog,"cramorant",min_ivs=(10,10,10),
                        selected_ivs=((0,0,0),))

    def test_explicit_iv_is_preserved_even_with_small_top_limit(self):
        data=compare_ivs(self.catalog,"cramorant",top_n=1,
                         selected_ivs=((15,15,15),))
        self.assertTrue(any(tuple(row["stats"]["ivs"])==(15,15,15)
                 for row in data["selected_profiles"]))

    def test_reject_dangerous_special_fast_move_as_if_ordinary(self):
        with self.assertRaisesRegex(ValueError,"Unsupported special"):
            compare_ivs(self.catalog,"aegislash_shield",focal_fast="AEGISLASH_CHARGE_PSYCHO_CUT")

    def test_core_profiles_are_included_even_when_top_is_one(self):
        result=compare_ivs(self.catalog,"cramorant",top_n=1)
        names={name for item in result["selected_profiles"]
               for name in item["reason_codes"]}
        self.assertTrue({"max_attack","max_defense","max_hp","max_bulk","max_stat_product"}.issubset(names))
        self.assertTrue(all(item["per_opponent"] for item in result["selected_profiles"]))

    def test_published_opponent_reference_cannot_bypass_iv_floor(self):
        p=self.catalog.species["cramorant"]
        self.assertLess(p["defaultIVs"]["cp1500"][1],10)
        profiles=opponent_scenarios(p,self.cpms,min_ivs=(10,10,10))
        self.assertNotIn("published_reference",{x.profile for x in profiles})
        self.assertTrue(all(all(v>=10 for v in x.stats.ivs) for x in profiles))

    def test_explicit_opponent_ivs_cannot_bypass_floor(self):
        with self.assertRaisesRegex(ValueError,"below the specified opponent IV floor"):
            compare_ivs(self.catalog,"cramorant",opponents=("altaria",),
                        opponent_min_ivs=(10,10,10),
                        opponent_ivs={"altaria":(0,15,15)},top_n=2)

    def test_explicit_opponent_at_floor_still_allowed(self):
        report=compare_ivs(self.catalog,"cramorant",opponents=("altaria",),
                           opponent_min_ivs=(10,10,10),
                           opponent_ivs={"altaria":(10,10,10)},top_n=2)
        profiles=[p for p in report["opponent_scenarios"]
                  if p["species_id"]=="altaria"
                  and p["profile"]=="explicit_opponent_iv"]
        self.assertEqual(len(profiles),1)
        self.assertEqual(tuple(profiles[0]["ivs"]),(10,10,10))

    def test_custom_opponent_iv_avoids_average_assumption(self):
        result=compare_ivs(self.catalog,"cramorant",opponents=("altaria",),
                   opponent_ivs={"altaria":(15,15,15)},top_n=8)
        extra=[x for x in result["opponent_scenarios"]
               if x["species_id"]=="altaria" and x["profile"]=="explicit_opponent_iv"]
        self.assertEqual(len(extra),1)
        self.assertEqual(tuple(extra[0]["ivs"]),(15,15,15))

    def test_cannot_supply_opponent_ivs_for_unlisted_opponent(self):
        with self.assertRaisesRegex(ValueError,"corresponding named opponent"):
            compare_ivs(self.catalog,"cramorant",
                        opponent_ivs={"altaria":(15,15,15)})

    def test_multiple_named_opponents_included_not_just_mirror(self):
        data=compare_ivs(self.catalog,"cramorant",
                         opponents=("melmetal","altaria"),top_n=20)
        mons={s["species_id"] for s in data["opponent_scenarios"]}
        self.assertEqual(mons,{"cramorant","melmetal","altaria"})
        self.assertGreater(len(data["opponent_scenarios"]),3)


if __name__=="__main__":
    unittest.main()

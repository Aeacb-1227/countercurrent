"""Source cup filters must remain separate from live verified eligibility."""
import unittest
from copy import deepcopy

from countercurrent.catalog import Catalog
from countercurrent.cli import run
from countercurrent.source_cup_filters import source_cup_filter_audit, _matches, _filters


class CupSourceRuleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog=Catalog.pinned()

    def test_source_color_cup_type_filter_includes_fire_not_dragon_flying(self):
        result=source_cup_filter_audit(
            self.catalog,cup_name="colormega",cp_cap=1500)
        selected={r["species_id"]:r for r in result["listed_species"]}
        self.assertTrue(selected["typhlosion"]["source_filter_matches"])
        self.assertFalse(selected["altaria"]["source_filter_matches"])
        self.assertEqual(result["status"],"source_cup_filter_hypothesis_only")
        self.assertFalse(result["current_format_verified"])
        self.assertEqual(result["total_source_species"],len(self.catalog.species))
        self.assertEqual(result["source_filter_matches"]+
                         result["source_filter_excludes"],len(self.catalog.species))

    def test_source_release_flag_does_not_gate_source_filter_matches(self):
        result=source_cup_filter_audit(
            self.catalog,cup_name="all",cp_cap=1500,species_id="pecharunt")
        row=result["listed_species"][0]
        self.assertFalse(row["source_release_flag"])
        self.assertTrue(row["source_filter_matches"])
        self.assertEqual(row["live_cup_legality"],"not_independently_verified")

    def test_include_is_or_exclude_wins_even_if_included(self):
        p={"speciesId":"typhlosion","types":["fire"],"tags":["shadow"],
           "fastMoves":["EMBER"],"chargedMoves":["BLAST_BURN"]}
        q={"speciesId":"altaria","types":["dragon","flying"],"tags":[],
           "fastMoves":["DRAGON_BREATH"],"chargedMoves":["MOONBLAST"]}
        inc=(("type",("fire",),(),"include[0]"),("id",("altaria",),(),"include[1]"))
        exc=(("tag",("shadow",),(),"exclude[0]"),)
        self.assertTrue(any(_matches(p,k,v) for k,v,_,_ in inc))
        self.assertTrue(any(_matches(q,k,v) for k,v,_,_ in inc))
        self.assertTrue(any(_matches(p,k,v) for k,v,_,_ in exc))
        self.assertFalse(any(_matches(q,k,v) for k,v,_,_ in exc))

    def test_league_specific_filter_and_empty_values_have_no_effect(self):
        raw=deepcopy(self.catalog.raw)
        raw["cups"]=[{"name":"testcap",
              "include":[{"filterType":"id","values":[]},
                         {"filterType":"type","values":["fire"],"leagues":[1500]}],
              "exclude":[{"filterType":"type","values":[]},
                         {"filterType":"id","values":["typhlosion"],"leagues":[2500]}]}]
        c=Catalog(raw)
        fifteen=source_cup_filter_audit(c,cup_name="testcap",cp_cap=1500,
                                       species_id="typhlosion")
        twentyfive=source_cup_filter_audit(c,cup_name="testcap",cp_cap=2500,
                                          species_id="typhlosion")
        self.assertTrue(fifteen["listed_species"][0]["source_filter_matches"])
        self.assertFalse(twentyfive["listed_species"][0]["source_filter_matches"])

    def test_unknown_filters_and_malformed_values_fail_closed(self):
        cup={"include":[{"filterType":"new_hidden_eligibility","values":[]}],
             "exclude":[]}
        with self.assertRaisesRegex(ValueError,"Unsupported source cup"):
            _filters(cup,"include")
        for malformed in ("fire", None, {"type":"fire"}):
            with self.subTest(value=malformed):
                with self.assertRaisesRegex(ValueError,"Unsupported source cup"):
                    _filters({"include":[{"filterType":"type","values":malformed}]},"include")

    def test_evolution_flag_is_narrowly_source_declared(self):
        mother={"speciesId":"a","family":{"evolutions":[{"id":"b"}]}}
        final={"speciesId":"b","family":{"evolutions":[]}}
        self.assertTrue(_matches(mother,"evolution",(1,)))
        self.assertFalse(_matches(final,"evolution",(1,)))
        with self.assertRaisesRegex(ValueError,"Evolution filter"):
            _filters({"include":[{"filterType":"evolution","values":[True]}]},"include")

    def test_read_only_cli_scope_keeps_global_counts_no_rank(self):
        full=run(["source-cup-filters","--cup","colormega","--summary-only"])
        self.assertEqual(full["listed_species"],[])
        self.assertEqual(full["total_source_species"],len(self.catalog.species))
        self.assertEqual(full["strategic_rankings"],[])
        self.assertEqual(full["build_priorities"],[])
        self.assertTrue(full["unapplied_cp_and_obtainability_checks"])
        with self.assertRaisesRegex(ValueError,"absent or ambiguous"):
            run(["source-cup-filters","--cup","invented"])
        with self.assertRaisesRegex(ValueError,"Unknown source-declared"):
            run(["source-cup-filters","--cup","colormega","--species","invented"])


if __name__=="__main__":
    unittest.main()

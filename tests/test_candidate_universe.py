"""Unranked census must not silently exclude source entries or legal slot counts."""
import unittest

from countercurrent.candidate_universe import source_candidate_census
from countercurrent.catalog import Catalog
from countercurrent.cli import run


class SourceCandidateCensusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def test_all_source_species_scanned_including_unreleased(self):
        report=source_candidate_census(self.catalog)
        self.assertEqual(report["source_species_scanned"],len(self.catalog.species))
        self.assertEqual(len(report["listed_species"]),len(self.catalog.species))
        self.assertEqual(report["strategic_rankings"],[])
        self.assertEqual(report["build_priorities"],[])
        self.assertTrue(report["canonical_source_sha256"])
        ids={r["species_id"] for r in report["listed_species"]}
        self.assertEqual(ids,set(self.catalog.species))
        row=next(r for r in report["listed_species"] if r["species_id"]=="pecharunt")
        self.assertFalse(row["source_release_flag"])
        self.assertEqual(row["active_game_legality"],"not_independently_verified")
        # Form IDs such as 'zacian_crowned' may contain the substring
        # "owned"; inspect schema keys rather than Pokémon names or values.
        forbidden={"owner", "owned", "ownership", "ownership_state",
                   "strategic_rank", "stat_product_rank", "score"}
        self.assertTrue(all(forbidden.isdisjoint(item)
                            for item in report["listed_species"]))

    def test_one_charge_alternatives_do_not_change_existing_two_slot_api(self):
        ordinary=self.catalog.move_sets("melmetal")
        all_options=self.catalog.move_sets(
            "melmetal",include_one_charge_variants=True)
        self.assertEqual(len(ordinary),21)
        self.assertEqual(len(all_options),28)
        self.assertEqual(sum(len(x.charged_moves)==1 for x in all_options),7)
        self.assertEqual(sum(len(x.charged_moves)==2 for x in all_options),21)
        self.assertEqual(len(set((x.fast_move,x.charged_moves) for x in all_options)),28)

    def test_census_count_matches_explicit_enumeration(self):
        report=source_candidate_census(self.catalog,species_id="melmetal",
                                       list_sets=True)
        row=report["listed_species"][0]
        self.assertEqual(row["one_charge_slot_candidates"],7)
        self.assertEqual(row["two_charge_slot_candidates"],21)
        self.assertEqual(len(report["listed_move_sets"]),28)
        self.assertEqual(sum(len(x["charged_moves"])==1
                             for x in report["listed_move_sets"]),7)
        self.assertEqual(report["source_species_scanned"],len(self.catalog.species))

    def test_dynamic_extra_move_is_flagged_never_ordinary_slot(self):
        report=source_candidate_census(self.catalog,species_id="beedrill_mega",
                                       list_sets=True)
        row=report["listed_species"][0]
        self.assertTrue(row["special_mechanics_review_required"])
        self.assertIn("FELL_STINGER_PLUS",row["source_extra_charged_move_ids"])
        self.assertTrue(all("FELL_STINGER_PLUS" not in item["charged_moves"]
                            for item in report["listed_move_sets"]))

    def test_summary_does_not_claim_all_species_are_released_or_playable(self):
        report=run(["candidate-universe","--summary-only"])
        self.assertEqual(report["listed_species"],[])
        self.assertEqual(report["status"],"unranked_source_candidate_census_only")
        totals=report["totals"]
        self.assertEqual(totals["species_and_form_entries"],len(self.catalog.species))
        self.assertGreater(totals["source_released_flag_false"],0)
        self.assertGreater(totals["all_source_declared_slot_candidates"],0)
        self.assertEqual(totals["one_charge_slot_candidates"]+
                         totals["two_charge_slot_candidates"],
                         totals["all_source_declared_slot_candidates"])

    def test_scoped_display_never_filters_global_source_census(self):
        result=run(["candidate-universe","--species","cramorant"])
        self.assertEqual(len(result["listed_species"]),1)
        self.assertEqual(result["listed_species"][0]["species_id"],"cramorant")
        self.assertEqual(result["source_species_scanned"],len(self.catalog.species))
        with self.assertRaisesRegex(ValueError,"Unknown source-declared"):
            run(["candidate-universe","--species","not_a_species"])
        with self.assertRaisesRegex(ValueError,"Listing sets requires"):
            run(["candidate-universe","--list-sets"])


if __name__=="__main__":
    unittest.main()

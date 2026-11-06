import unittest

from countercurrent.catalog import Catalog
from countercurrent.trait_index import (
    CONTEXT_TRAITS, DEFENSIVE_PROFILES, TRAITS,
    loadout_traits, search_traits, species_traits, trait_definitions,
)
from countercurrent.catalog import load_reference_cpm


class TraitIndexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()
        cls.cpms = load_reference_cpm()

    def species(self, name):
        return species_traits(self.catalog, self.catalog.species[name], self.cpms)

    def loadout(self, species, fast, *charged):
        return loadout_traits(self.catalog, self.catalog.species[species],
                              fast, charged, self.species(species))

    def test_species_defense_traits_independent_of_moves(self):
        d = self.species("dunsparce")
        self.assertIn("single_type", d["traits"])
        self.assertIn("weak_to_fighting", d["traits"])
        self.assertIn("deep_resists_ghost", d["traits"])
        self.assertIn("reference_gl_bulk_ge_20000", d["traits"])
        self.assertEqual(d["defensive_multipliers"]["ghost"], 0.390625)
        self.assertEqual(len(d["defensive_multipliers"]), 18)
        self.assertTrue(d["review"]["source_legality_not_independently_verified"])
        q = self.species("quagsire")
        self.assertIn("double_weak_to_grass", q["traits"])
        self.assertIn("double_weakness", q["traits"])
        self.assertEqual(q["defensive_multipliers"]["grass"], 2.56)

    def test_fast_and_charged_set_change_a_species_traits(self):
        fast = self.loadout("dunsparce", "BITE", "DRILL_RUN", "ROCK_SLIDE")
        slow = self.loadout("dunsparce", "ROLLOUT", "DRILL_RUN", "ROCK_SLIDE")
        self.assertIn("first_charge_le_10_turns", fast["traits"])
        self.assertNotIn("first_charge_le_10_turns", slow["traits"])
        self.assertEqual(fast["metrics"]["first_charge_turns"], 10)
        self.assertEqual(slow["metrics"]["first_charge_turns"], 12)
        self.assertEqual(fast["metrics"]["charged_move_first_turns"]["ROCK_SLIDE"], 12)
        tomb = self.loadout("cradily", "BULLET_SEED", "GRASS_KNOT", "ROCK_TOMB")
        no_tomb = self.loadout("cradily", "BULLET_SEED", "GRASS_KNOT", "ROCK_SLIDE")
        self.assertIn("guaranteed_opponent_attack_drop", tomb["traits"])
        self.assertNotIn("guaranteed_opponent_attack_drop", no_tomb["traits"])

    def test_bait_nuke_needs_costlier_move_to_be_more_powerful(self):
        # The old rule mistakenly treated Wild Charge + weaker Thunderbolt
        # as a bait/nuke pair merely because there was an energy gap.
        bad_geometry = self.loadout("pikachu", "THUNDER_SHOCK",
                                    "WILD_CHARGE", "THUNDERBOLT")
        self.assertNotIn("bait_nuke_energy_gap_10", bad_geometry["traits"])
        # Cheap Crunch and substantially more expensive, more powerful
        # Hydro Pump genuinely have the stated energy and power geometry.
        valid_geometry = self.loadout("feraligatr", "SHADOW_CLAW",
                                      "CRUNCH", "HYDRO_PUMP")
        self.assertIn("bait_nuke_energy_gap_10", valid_geometry["traits"])

    def test_obstruct_tags_both_defense_effects(self):
        row = self.loadout("obstagoon", "COUNTER", "OBSTRUCT", "NIGHT_SLASH")
        self.assertIn("guaranteed_self_defense_boost", row["traits"])
        self.assertIn("guaranteed_opponent_defense_drop", row["traits"])
        self.assertNotIn("guaranteed_self_defense_drop", row["traits"])

    def test_hisuian_electrode_risk_is_exact_move_loadout(self):
        charge = self.loadout("electrode_hisuian", "THUNDER_SHOCK",
                              "WILD_CHARGE", "ENERGY_BALL")
        swift = self.loadout("electrode_hisuian", "THUNDER_SHOCK",
                             "SWIFT", "ENERGY_BALL")
        self.assertIn("guaranteed_self_defense_drop", charge["traits"])
        self.assertNotIn("guaranteed_self_defense_drop", swift["traits"])
        self.assertIn("first_charge_le_10_turns", charge["traits"])
        self.assertIn("two_charged_types", charge["traits"])

    def test_move_access_tags_are_not_owner_readiness(self):
        f = self.loadout("feraligatr", "SHADOW_CLAW",
                         "HYDRO_CANNON", "ICE_BEAM")
        self.assertIn("elite_source_move", f["traits"])
        self.assertTrue(f["source_moves_are_not_confirmed_currently_accessible"])
        no_elite = self.loadout("feraligatr", "SHADOW_CLAW", "CRUNCH", "ICE_BEAM")
        self.assertNotIn("elite_source_move", no_elite["traits"])

    def test_special_and_zero_energy_fast_are_preserved(self):
        special = self.species("mimikyu")
        self.assertIn("form_change_route", special["traits"])
        self.assertIn("needs_mechanics_review", special["traits"])
        # Ditto's Transform is a source fast slot but cannot accumulate
        # ordinary charge energy; never divide by zero or erase this form.
        candidates = [p for p in self.catalog.species.values()
                      if "TRANSFORM" in p["fastMoves"]]
        self.assertTrue(candidates)
        p = candidates[0]
        row = self.loadout(p["speciesId"], "TRANSFORM", p["chargedMoves"][0])
        self.assertIn("selected_fast_unusable", row["traits"])
        self.assertIsNone(row["metrics"]["first_charge_turns"])
        self.assertIsNone(row["metrics"]["charged_move_first_turns"][p["chargedMoves"][0]])

    def test_trait_definitions_scoped_and_context_deferred(self):
        defs = trait_definitions()
        self.assertGreaterEqual(len(DEFENSIVE_PROFILES), 171)
        self.assertTrue(defs["thresholds_are_literal_not_population_rank_cutoffs"])
        self.assertEqual(TRAITS["deep_resists_ghost"].scope, "species")
        self.assertEqual(TRAITS["guaranteed_self_defense_drop"].scope, "loadout")
        self.assertIn("safe_switch", CONTEXT_TRAITS)
        self.assertNotIn("safe_switch", TRAITS)
        self.assertTrue(all(t["status"] == "needs_full_team_or_human_evidence"
                            for t in defs["contextual_traits_not_auto_assigned"]))

    def test_lexical_paging_is_lossless_across_single_and_dual_charge_sets(self):
        base = {"species_id": "dunsparce", "fast_move": "BITE", "limit": 2}
        expected = []
        cursor, digest, fingerprint = None, None, None
        pages = 0
        while True:
            query = dict(base)
            if cursor is not None:
                query["cursor"] = cursor
                query["expected_source_sha256"] = digest
                query["expected_query_sha256"] = fingerprint
            output = search_traits(self.catalog, query)
            digest = output["canonical_source_sha256"]
            fingerprint = output["query_sha256"]
            pages += 1
            expected.extend(x["key"] for x in output["results"])
            if not output["has_more_matching_results"]:
                break
            cursor = output["next_cursor"]
            self.assertIsNotNone(cursor)
        self.assertEqual(pages, 3)
        self.assertEqual(expected, sorted(expected))
        self.assertEqual(len(expected), 6)
        self.assertEqual(len(set(expected)), 6)
        self.assertIn("dunsparce|BITE|DRILL_RUN", expected)
        self.assertIn("dunsparce|BITE|DRILL_RUN|ROCK_SLIDE", expected)

    def test_bounded_search_reports_unknown_matches_and_lossless_progress(self):
        # Zero returned matches does not imply zero remaining matches when a
        # finite examination budget has been exhausted.
        base = {
            "species_id": "dunsparce", "fast_move": "BITE",
            "charged_slots": 2,
            "require_loadout_traits": ["guaranteed_self_attack_drop"],
            "limit": 30, "max_evaluated_loadouts": 1,
        }
        old_cursor, digest, fingerprint = None, None, None
        scanned_cursors = []
        for _ in range(4):
            q = dict(base)
            if old_cursor is not None:
                q.update(cursor=old_cursor,
                         expected_source_sha256=digest,
                         expected_query_sha256=fingerprint)
            part = search_traits(self.catalog, q)
            digest = part["canonical_source_sha256"]
            fingerprint = part["query_sha256"]
            self.assertEqual(part["page_size"], 0)
            self.assertEqual(part["results"], [])
            self.assertLessEqual(part["search_loadouts_evaluated_this_page"], 1)
            if part["scan_budget_exhausted"]:
                self.assertIsNone(part["has_more_matching_results"])
                self.assertFalse(part["query_exhausted_on_this_page"])
                self.assertIsNotNone(part["next_cursor"])
            else:
                self.assertFalse(part["has_more_matching_results"])
                self.assertTrue(part["query_exhausted_on_this_page"])
                break
            old_cursor = part["next_cursor"]
            scanned_cursors.append(old_cursor)
        self.assertEqual(scanned_cursors, sorted(set(scanned_cursors)))
        self.assertGreaterEqual(len(scanned_cursors), 2)

    def test_changing_search_scan_budget_preserves_query_fingerprint(self):
        q = {"species_id": "dunsparce", "fast_move": "BITE",
             "max_evaluated_loadouts": 1}
        first = search_traits(self.catalog, q)
        self.assertTrue(first["scan_budget_exhausted"])
        second = search_traits(self.catalog, {
            **q, "max_evaluated_loadouts": 20,
            "cursor": first["next_cursor"],
            "expected_source_sha256": first["canonical_source_sha256"],
            "expected_query_sha256": first["query_sha256"],
        })
        self.assertEqual(second["query_sha256"], first["query_sha256"])
        self.assertFalse(second["scan_budget_exhausted"])
        self.assertTrue(second["query_exhausted_on_this_page"])

    def test_cursor_fails_closed_after_filter_change(self):
        first = search_traits(self.catalog, {
            "species_id": "dunsparce", "fast_move": "BITE", "limit": 1,
        })
        self.assertTrue(first["has_more_matching_results"])
        base = {
            "species_id": "dunsparce", "fast_move": "BITE", "limit": 1,
            "cursor": first["next_cursor"],
            "expected_source_sha256": first["canonical_source_sha256"],
            "expected_query_sha256": first["query_sha256"],
        }
        second = search_traits(self.catalog, base)
        self.assertNotEqual(first["results"][0]["key"],
                            second["results"][0]["key"])
        with self.assertRaisesRegex(ValueError, "query changed"):
            search_traits(self.catalog, {
                **base,
                "require_loadout_traits": ["first_charge_le_10_turns"],
            })
        # A caller can change *page size* without altering the filter.
        bigger = search_traits(self.catalog, {**base, "limit": 10})
        self.assertTrue(bigger["results"])

    def test_species_query_scans_all_without_rank_or_ownership(self):
        out = search_traits(self.catalog, {
            "mode": "species", "require_species_traits": ["weak_to_fighting"],
            "limit": 5,
        })
        self.assertTrue(out["has_more_matching_results"])
        self.assertEqual(out["page_size"], 5)
        self.assertEqual(out["all_source_species_form_entries"], len(self.catalog.species))
        self.assertFalse(out["owned_collection_consulted"])
        self.assertFalse(out["live_legality_independently_verified"])
        self.assertEqual(out["strategic_rankings"], [])
        self.assertIsNone(out["total_matches_across_all_pages"])
        self.assertTrue(all("weak_to_fighting" in x["traits"] for x in out["results"]))

    def test_search_filters_species_and_specific_loadouts(self):
        out = search_traits(self.catalog, {
            "mode": "loadout", "species_id": "cradily",
            "fast_move": "BULLET_SEED", "charged_slots": 2,
            "contains_charged_moves": ["ROCK_TOMB"],
            "require_loadout_traits": ["guaranteed_opponent_attack_drop"],
        })
        self.assertFalse(out["has_more_matching_results"])
        self.assertEqual(len(out["results"]), 4)
        self.assertTrue(all(x["species_id"] == "cradily" and
                            x["fast_move"] == "BULLET_SEED" and
                            "ROCK_TOMB" in x["charged_moves"] for x in out["results"]))
        # A single source form can have both high-pressure and self-risk loadouts.
        with_drop = search_traits(self.catalog, {
            "species_id": "electrode_hisuian", "charged_slots": 2,
            "contains_charged_moves": ["WILD_CHARGE"],
            "require_loadout_traits": ["guaranteed_self_defense_drop"],
        })
        self.assertTrue(with_drop["results"])
        without_drop = search_traits(self.catalog, {
            "species_id": "electrode_hisuian", "charged_slots": 2,
            "exclude_loadout_traits": ["guaranteed_self_defense_drop"],
        })
        self.assertTrue(without_drop["results"])
        self.assertTrue(all("guaranteed_self_defense_drop" not in x["traits"]
                            for x in without_drop["results"]))

    def test_smeargle_huge_source_form_can_be_narrowly_queried(self):
        out = search_traits(self.catalog, {
            "species_id": "smeargle", "fast_move": "THUNDER_SHOCK",
            "charged_slots": 1,
            "limit": 3,
        })
        self.assertEqual(out["page_size"], 3)
        self.assertTrue(out["has_more_matching_results"])
        self.assertTrue(all(x["species_id"] == "smeargle" and
                            len(x["charged_moves"]) == 1
                            for x in out["results"]))
        excluded=search_traits(self.catalog,dict(species_id='smeargle',charged_slots=2,limit=3))
        self.assertEqual(excluded['page_size'],0)


    def test_near_miss_finds_alternative_moves_without_pretending_rank(self):
        strict = search_traits(self.catalog, {
            "species_id": "dunsparce", "charged_slots": 2,
            "require_loadout_traits": ["fast_ept_ge_4", "fast_one_turn"],
            "limit": 20,
        })
        relaxed = search_traits(self.catalog, {
            "species_id": "dunsparce", "charged_slots": 2,
            "require_loadout_traits": ["fast_ept_ge_4", "fast_one_turn"],
            "max_missing_loadout_traits": 1,
            "limit": 30,
        })
        assert_bite = [row for row in strict["results"]
                       if row["fast_move"] == "BITE"]
        self.assertTrue(assert_bite)
        rollout = [row for row in relaxed["results"]
                   if row["fast_move"] == "ROLLOUT"]
        self.assertTrue(rollout)
        self.assertTrue(all(row["missing_requested_loadout_traits"] ==
                            ["fast_one_turn"] for row in rollout))
        self.assertEqual(relaxed["strategic_rankings"], [])

    def test_special_state_pokemon_keeps_huge_move_pool_visible(self):
        smeargle = self.species("smeargle")
        self.assertIn("needs_mechanics_review", smeargle["traits"])
        self.assertTrue(smeargle["review"]["mechanical_special_route"])

    def test_refuse_unknown_wrong_scope_stale_cursor_and_bad_shapes(self):
        invalid = [
            {"mode": "ranked"},
            {"require_species_traits": ["safe_switch"]},
            {"require_species_traits": ["fast_ept_ge_4"]},
            {"require_loadout_traits": ["weak_to_grass"]},
            {"exclude_loadout_traits": "fast_one_turn"},
            {"contains_charged_moves": "?"},
            {"charged_slots": True},
            {"limit": False},
            {"limit": 0},
            {"max_evaluated_loadouts": 0},
            {"max_evaluated_loadouts": True},
            {"mode": "species", "max_evaluated_loadouts": 12},
            {"mode": "species", "charged_slots": 2},
            {"mode": "species", "require_loadout_traits": []},
            {"mode": "species", "max_missing_loadout_traits": 0},
            {"max_missing_loadout_traits": 1},
            {"require_species_traits": ["weak_to_fire"],
             "max_missing_species_traits": 2},
            {"require_species_traits": ["weak_to_fire"],
             "max_missing_species_traits": True},
            {"cursor": "dunsparce|BITE|DRILL_RUN"},
            {"expected_source_sha256": "stale", "mode": "species"},
            {"not_an_account_roster": ["feraligatr"]},
        ]
        for query in invalid:
            with self.subTest(query=query), self.assertRaises(ValueError):
                search_traits(self.catalog, query)


if __name__ == "__main__":
    unittest.main()

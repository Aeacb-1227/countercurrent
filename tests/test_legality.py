"""Pinned-source release filter: cite the snapshot, and do not invent live legality."""
import unittest

from countercurrent.catalog import Catalog
from countercurrent.experiment_cache import dependencies
from countercurrent.experiments import experiment_request, search_candidates, source_pool
from countercurrent.legality import form_admitted, move_access, release_manifest
from countercurrent.rulesets import require_released, ruleset_preflight
from test_experiments import request


class ReleaseFilterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def test_manifest_cites_the_pinned_snapshot_and_leaves_live_status_unknown(self):
        manifest = release_manifest(self.catalog, "source_released")
        citation = manifest["citation"]
        self.assertEqual(citation["publisher"], "PvPoke")
        self.assertEqual(citation["local_path"], "data/pvpoke/gamemaster.json")
        self.assertEqual(citation["upstream_timestamp"], self.catalog.raw["timestamp"])
        self.assertEqual(citation["catalog_sha256"], dependencies(self.catalog)["catalog_sha256"])
        self.assertEqual(citation["fields"]["form_release"], "pokemon[].released")
        self.assertGreater(manifest["counts"]["source_release_flag_false"], 0)
        self.assertEqual(manifest["counts"]["source_release_flag_not_boolean"], 0)
        self.assertFalse(manifest["live_legality_verified"])
        self.assertIsNone(manifest["independent_corroboration"])
        self.assertFalse(manifest["obtainable_equipment_verified"])
        self.assertIn("pokemon.released", manifest["uncertainty"])
        unused = " ".join(manifest["unused_source_fields"])
        self.assertIn("greatLeagueIneligible", unused)
        self.assertIn("teambuilderexclude", unused)
        rules = ruleset_preflight({"format_id": "great-hypothesis"}, catalog=self.catalog)
        self.assertEqual(rules["release_manifest"]["citation"]["catalog_sha256"], citation["catalog_sha256"])
        self.assertEqual(rules["eligibility_mode"], "source_released")

    def test_default_pool_excludes_source_unreleased_forms_and_keeps_the_census(self):
        groups, census = source_pool(self.catalog, ["manaphy", "quagsire"])
        self.assertTrue(any(build.species_id == "quagsire" for builds in groups.values() for build in builds))
        self.assertFalse(any(build.species_id == "manaphy" for builds in groups.values() for build in builds))
        row = next(item for item in census if item["species_id"] == "manaphy")
        self.assertEqual(row["modelable_loadouts"], 0)
        self.assertGreater(row["source_loadouts"], 0)
        self.assertIn("source_unreleased_under_selected_eligibility", row["exceptions"])
        self.assertFalse(row["source_released_flag"])
        teams, coverage = search_candidates(self.catalog, {
            "max_candidates": 4, "candidate_species": ["quagsire", "altaria", "melmetal", "manaphy"]})
        self.assertTrue(teams)
        self.assertTrue(all(build.species_id != "manaphy" for team in teams for build in team))
        self.assertEqual(coverage["eligibility_mode"], "source_released")

    def test_explicit_research_keeps_a_false_flag_visible(self):
        admitted, reason = form_admitted(self.catalog.species["manaphy"], "source_all")
        self.assertTrue(admitted)
        self.assertEqual(reason, "explicit_source_all_research")
        groups, census = source_pool(self.catalog, ["manaphy"], eligibility="source_all")
        self.assertGreater(next(item for item in census if item["species_id"] == "manaphy")["modelable_loadouts"], 0)
        self.assertTrue(any(build.species_id == "manaphy" for builds in groups.values() for build in builds))

    def test_missing_boolean_flag_is_excluded_in_both_modes(self):
        catalog = self.catalog.snapshot()
        catalog.species["quagsire"]["released"] = 1
        for mode in ("source_released", "source_all"):
            admitted, reason = form_admitted(catalog.species["quagsire"], mode)
            self.assertFalse(admitted)
            self.assertEqual(reason, "source_release_flag_missing_or_not_boolean")
            with self.subTest(mode=mode):
                with self.assertRaisesRegex(ValueError, "boolean source release flag"):
                    require_released(catalog, ["quagsire"], mode, context="Anchor")
        groups, census = source_pool(catalog, ["quagsire"])
        self.assertEqual(groups, {})
        self.assertIn("source_release_flag_missing_or_not_boolean", census[0]["exceptions"])

    def test_ranking_and_team_builder_lists_are_not_release_filters(self):
        self.assertIn("mewtwo", self.catalog.raw["greatLeagueIneligible"])
        admitted, reason = form_admitted(self.catalog.species["mewtwo"], "source_released")
        self.assertTrue(admitted)
        self.assertEqual(reason, "source_released_flag_true")
        pokemon = self.catalog.species["pumpkaboo_small"]
        self.assertIn("teambuilderexclude", pokemon["tags"])
        self.assertTrue(pokemon["released"])
        self.assertTrue(form_admitted(pokemon, "source_released")[0])

    def test_move_lists_classify_elite_and_legacy_without_dropping_them(self):
        quagsire = self.catalog.species["quagsire"]
        elite = move_access(quagsire, "AQUA_TAIL", "charged")
        ordinary = move_access(quagsire, "EARTHQUAKE", "charged")
        absent = move_access(quagsire, "COUNTER", "fast")
        self.assertTrue(elite["admitted"])
        self.assertEqual(elite["access_classes"], ["source_elite"])
        self.assertFalse(elite["current_obtainability_verified"])
        self.assertEqual(ordinary["access_classes"], ["source_declared_slot"])
        self.assertFalse(absent["admitted"])
        self.assertEqual(absent["reason"], "not_in_source_declared_move_list")
        legacy = move_access(self.catalog.species["grimer"], "ACID", "fast")
        self.assertTrue(legacy["admitted"])
        self.assertEqual(legacy["access_classes"], ["source_legacy"])
        hidden = move_access(self.catalog.species["starmie"], "HIDDEN_POWER_WATER", "fast")
        self.assertTrue(self.catalog.moves["HIDDEN_POWER_WATER"].get("unlisted"))
        self.assertTrue(hidden["admitted"])

    def test_scored_report_cites_release_and_move_class_on_the_tested_team(self):
        report = experiment_request(self.catalog, request())
        manifest = report["ruleset"]["release_manifest"]
        self.assertEqual(manifest["citation"]["catalog_sha256"], report["dependencies"]["catalog_sha256"])
        self.assertEqual(manifest["citation"]["upstream_timestamp"], self.catalog.raw["timestamp"])
        self.assertFalse(report["live_format_legality_verified"])
        original = next(row for row in report["results"] if row["team_id"] == report["original_team_id"])
        quagsire = next(member for member in original["source_legality"] if member["species_id"] == "quagsire")
        self.assertTrue(quagsire["admitted_for_mode"])
        self.assertTrue(quagsire["source_release_flag"])
        self.assertFalse(quagsire["live_legality_verified"])
        aqua = next(move for move in quagsire["moves"] if move["move_id"] == "AQUA_TAIL")
        self.assertEqual(aqua["access_classes"], ["source_elite"])
        self.assertTrue(any("release_manifest" in line for line in report["limits"]))

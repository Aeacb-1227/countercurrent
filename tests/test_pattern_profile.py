import unittest

from countercurrent.battle_causes import attribution_record, classify_note
from countercurrent.catalog import Catalog
from countercurrent.opponent_archetypes import tag_species
from countercurrent.pasted_battle_log import parse_pasted_log, resolve_battle_names, ForgivingNames
from countercurrent.pattern_profile import (
    apply_pattern_overlay, build_pattern_profile, merge_aggregate_profiles,
)
from countercurrent.season_overlay import DAYDREAM_DESTINATIONS
from countercurrent.switch_exceptions import switch_exceptions


class CauseAttributionTests(unittest.TestCase):
    def test_explicit_notes_are_classified_and_blank_losses_stay_unattributed(self):
        self.assertEqual(classify_note("misclick"), ("execution",))
        self.assertEqual(classify_note("missed catch"), ("missed_catch",))
        self.assertEqual(classify_note("", lag=True), ("lag",))
        self.assertEqual(classify_note(""), ())

    def test_parser_keeps_trailing_execution_notes(self):
        catalog = Catalog.pinned(season=DAYDREAM_DESTINATIONS)
        log = parse_pasted_log(
            "Jellicent, Drapion, Azumarill L misclick\n"
            "Altaria, Skarmory, Azumarill L\n",
            catalog=catalog)
        self.assertEqual(log.battles[0].note, "misclick")
        self.assertIsNone(log.battles[1].note)
        names = ForgivingNames(catalog)
        battles, _ = resolve_battle_names(log, names)
        self.assertEqual(attribution_record(battles[0])["loss_attribution"], "execution")
        self.assertEqual(attribution_record(battles[1])["loss_attribution"], "unattributed")


class ArchetypeAndProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned(season=DAYDREAM_DESTINATIONS)

    def test_species_tags_come_from_stats_and_reference_moves(self):
        tagged = tag_species(self.catalog, "azumarill", fmt="great")
        self.assertTrue(tagged["resolved"])
        self.assertFalse(tagged["moves_observed"])
        self.assertEqual(tagged["equipment_basis"], "standard_meta_moveset")
        self.assertTrue(tagged["metrics"]["stat_product"] > 0)
        self.assertTrue(set(tagged["tags"]) <= {
            "bulky", "glass_cannon", "fast_move_pressure",
            "charged_move_pressure", "spammy", "nuke",
        })

    def test_clodsire_is_not_tagged_from_unused_movepool_moves(self):
        tagged = tag_species(self.catalog, "clodsire", fmt="great")
        self.assertEqual(tagged["equipment_basis"], "standard_meta_moveset")
        self.assertIn("ACID_SPRAY", self.catalog.species["clodsire"]["chargedMoves"])
        self.assertNotIn("ACID_SPRAY", tagged["metrics"]["charged_moves"])
        self.assertEqual(tagged["metrics"]["fast_move"], "POISON_STING")
        noted = tag_species(self.catalog, "clodsire", fmt="great", observed={
            "fast_move": "POISON_STING", "charged_moves": ["ACID_SPRAY", "EARTHQUAKE"]})
        self.assertEqual(noted["equipment_basis"], "observed_off_meta_or_noted_moves")
        self.assertIn("ACID_SPRAY", noted["metrics"]["charged_moves"])

    def test_profile_separates_personal_scope_and_can_merge_without_player_id(self):
        catalog = self.catalog
        log = parse_pasted_log(
            "\n".join(["Jellicent, Drapion, Azumarill L"] * 6
                      + ["Altaria, Skarmory, Azumarill W"] * 4
                      + ["Medicham, Altaria, Skarmory L lag"] * 2),
            catalog=catalog)
        battles, _ = resolve_battle_names(log, ForgivingNames(catalog))
        personal = build_pattern_profile(battles, catalog=catalog, fmt="great")
        self.assertEqual(personal["scope"], "personal")
        self.assertEqual(personal["player_id"], "local")
        self.assertEqual(personal["attribution"]["losses"]["unattributed"], 6)
        self.assertEqual(personal["attribution"]["losses"]["by_cause"]["lag"], 2)
        self.assertFalse(personal["recommendation_feed"]["changes_original_battle_scores"])
        aggregate = merge_aggregate_profiles([personal, personal])
        self.assertEqual(aggregate["scope"], "aggregate")
        self.assertIsNone(aggregate["player_id"])
        self.assertEqual(aggregate["battles"], personal["battles"] * 2)
        self.assertNotIn("battle_annotations", aggregate)

    def test_overlay_does_not_claim_to_change_battle_scores(self):
        catalog = self.catalog
        log = parse_pasted_log("\n".join(["Jellicent, Drapion, Azumarill L"] * 8), catalog=catalog)
        battles, _ = resolve_battle_names(log, ForgivingNames(catalog))
        profile = build_pattern_profile(battles, catalog=catalog, fmt="great", min_sample=4)
        overlay = apply_pattern_overlay(
            [{"team_id": "t1", "team": [
                {"species_id": "azumarill"}, {"species_id": "altaria"}, {"species_id": "skarmory"}]}],
            profile, catalog, fmt="great")
        self.assertFalse(overlay["changes_original_battle_scores"])
        self.assertEqual(overlay["results"][0]["team_id"], "t1")


class SwitchExceptionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned(season=DAYDREAM_DESTINATIONS)

    def test_exceptions_are_concrete_lead_screens_not_generic_advice(self):
        team = [
            {"species_id": "quagsire", "fast_move": "MUD_SHOT", "charged_moves": ["AQUA_TAIL", "STONE_EDGE"]},
            {"species_id": "melmetal", "fast_move": "THUNDER_SHOCK", "charged_moves": ["ROCK_SLIDE", "SUPER_POWER"]},
            {"species_id": "altaria", "fast_move": "DRAGON_BREATH", "charged_moves": ["SKY_ATTACK", "DRAGON_PULSE"]},
        ]
        scenarios = [{
            "id": "ferry",
            "team": [
                {"species_id": "feraligatr", "fast_move": "SHADOW_CLAW", "charged_moves": ["HYDRO_CANNON", "ICE_BEAM"]},
                {"species_id": "dunsparce", "fast_move": "ROLLOUT", "charged_moves": ["DRILL_RUN", "ROCK_SLIDE"]},
                {"species_id": "whimsicott", "fast_move": "FAIRY_WIND", "charged_moves": ["SEED_BOMB", "MOONBLAST"]},
            ],
        }]
        report = switch_exceptions(self.catalog, team, scenarios)
        self.assertEqual(report["ordinary_plan"], "If the lead is losing, swap to the second member.")
        self.assertTrue(report["full_3v3_result"])
        self.assertTrue(report["screened_leads"])
        self.assertEqual(report["screened_leads"][0]["opponent_lead"], "feraligatr")
        self.assertIn("stay_utility", report["screened_leads"][0])
        for item in report["exceptions"]:
            self.assertIn(item["kind"], {"stay_in", "swap_to_closer", "no_safe_swap"})
            self.assertIn("Feraligatr", item["text"])
            self.assertNotIn("usually", item["text"].casefold())

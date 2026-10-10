import unittest

from countercurrent.catalog import Catalog
from countercurrent.loadout_tradeoffs import compare_loadouts


def setup(species, fast, left, right, other_fast=None):
    return {"species_id": species,
            "left": {"fast_move": fast, "charged_moves": left},
            "right": {"fast_move": other_fast or fast,
                      "charged_moves": right}}


class LoadoutTradeoffTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def compare(self, request):
        return compare_loadouts(self.catalog, request)

    def test_electrode_wild_charge_drops_risk_when_replaced(self):
        out = self.compare(setup(
            "electrode_hisuian", "THUNDER_SHOCK",
            ["WILD_CHARGE", "ENERGY_BALL"],
            ["SWIFT", "ENERGY_BALL"]))
        self.assertIn("guaranteed_self_defense_drop",
                      out["lost_move_specific_traits_with_right"])
        self.assertNotIn("guaranteed_self_defense_drop",
                         out["right"]["traits"])
        self.assertEqual(out["species_id"], "electrode_hisuian")
        self.assertEqual(out["left"]["charged_slots"], 2)
        self.assertFalse(out["full_3v3_matchups_ran"])
        self.assertFalse(out["strategic_ranking_available"])
        self.assertFalse(out["owner_roster_accessed"])
        self.assertTrue(out["live_format_and_move_access_unverified"])

    def test_rock_tomb_switch_removes_debuff_without_changing_typing(self):
        out = self.compare(setup(
            "cradily", "BULLET_SEED",
            ["GRASS_KNOT", "ROCK_TOMB"], ["GRASS_KNOT", "ROCK_SLIDE"]))
        self.assertIn("guaranteed_opponent_attack_drop",
                      out["lost_move_specific_traits_with_right"])
        self.assertEqual(out["left"]["species_id"],
                         out["right"]["species_id"])
        self.assertEqual(out["left"]["metrics"]["attack_types"],
                         out["right"]["metrics"]["attack_types"])
        self.assertIn("dual_type", out["species_traits_shared_between_loadouts"])

    def test_fast_change_cadence_delta_is_signed_not_quality_rank(self):
        out = self.compare(setup(
            "dunsparce", "BITE",
            ["DRILL_RUN", "ROCK_SLIDE"], ["DRILL_RUN", "ROCK_SLIDE"],
            other_fast="ROLLOUT"))
        pacing = out["metric_deltas_descriptive_only"]["first_charge_turns"]
        self.assertEqual(pacing, {
            "left": 10, "right": 12, "delta_right_minus_left": 2})
        self.assertIn("first_charge_le_10_turns",
                      out["lost_move_specific_traits_with_right"])
        self.assertIn("fast_one_turn",
                      out["lost_move_specific_traits_with_right"])
        self.assertTrue(out["risk_and_benefit_not_reduced_to_one_score"])

    def test_charged_order_is_not_a_made_up_separate_moveset(self):
        with self.assertRaisesRegex(ValueError, "identical loadouts"):
            self.compare(setup(
                "feraligatr", "SHADOW_CLAW",
                ["ICE_BEAM", "HYDRO_CANNON"],
                ["HYDRO_CANNON", "ICE_BEAM"]))

    def test_move_legality_is_source_only_and_malformed_fails(self):
        invalid = [
            {"species_id": "feraligatr", "left": {},
             "right": {}},
            setup("unknown_source_form", "BITE",
                  ["DRILL_RUN"], ["ROCK_SLIDE"]),
            setup("feraligatr", "FAKE_FAST", ["ICE_BEAM"], ["CRUNCH"]),
            setup("feraligatr", "SHADOW_CLAW",
                  ["WILD_CHARGE"], ["CRUNCH"]),
            setup("feraligatr", "SHADOW_CLAW",
                  ["CRUNCH", "CRUNCH"], ["ICE_BEAM"]),
            setup("feraligatr", "SHADOW_CLAW",
                  ["CRUNCH"], ["ICE_BEAM", "CRUNCH", "HYDRO_CANNON"]),
            {**setup("feraligatr", "SHADOW_CLAW",
                     ["CRUNCH"], ["ICE_BEAM"]), "rank": 1},
            {"species_id": "feraligatr", "left": {
                "fast_move": "SHADOW_CLAW", "charged_moves": ["CRUNCH"],
                "win_probability": 0.85},
             "right": {"fast_move": "SHADOW_CLAW",
                       "charged_moves": ["ICE_BEAM"]}},
        ]
        for req in invalid:
            with self.subTest(req=req), self.assertRaises(ValueError):
                self.compare(req)


if __name__ == "__main__":
    unittest.main()

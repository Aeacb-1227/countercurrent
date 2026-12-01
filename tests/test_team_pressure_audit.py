import unittest
import copy

from countercurrent.catalog import Catalog
from countercurrent.team_pressure_audit import audit_team_request
from research_engine.public_combat import attack_priority


def fast_team():
    return [
        {"species_id": "electrode_hisuian",
         "fast_move": "THUNDER_SHOCK",
         "charged_moves": ["WILD_CHARGE", "ENERGY_BALL"]},
        {"species_id": "dunsparce", "fast_move": "BITE",
         "charged_moves": ["DRILL_RUN", "ROCK_SLIDE"]},
        {"species_id": "feraligatr", "fast_move": "SHADOW_CLAW",
         "charged_moves": ["HYDRO_CANNON", "ICE_BEAM"]},
    ]


def request(team=None, threats=None):
    return {
        "format_id": "great-league-hypothetical",
        "cp_cap": 1500,
        "team": fast_team() if team is None else team,
        "threats": ["cramorant", "mimikyu", "quagsire"]
        if threats is None else threats,
    }


class StaticTeamPressureAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def audit(self, **kwargs):
        return audit_team_request(self.catalog, request(**kwargs))

    def test_pressure_cadence_and_guaranteed_debuff_annotated(self):
        report = self.audit()
        self.assertEqual(report["status"],
                         "source_only_static_team_pressure_audit")
        self.assertEqual([x["charged_moves"][0]["first_charge_turns"]
                          for x in report["team"]], [10, 10, 10])
        self.assertEqual(report["team"][0]["charged_moves"][0]
                         ["two_consecutive_charges_energy_only_turns"], 20)
        effect = report["team"][0]["charged_moves"][0]["effect"]
        self.assertEqual(effect["target"], "self")
        self.assertEqual(effect["buffs"], [0, -2])
        self.assertEqual(effect["apply_chance"], 1.0)
        self.assertTrue(effect["not_simulated"])
        self.assertEqual(report["team"][1]["charged_moves"][1]
                         ["first_charge_turns"], 12)
        self.assertEqual(report["team"][2]["charged_moves"][1]
                         ["first_charge_turns"], 14)

    def test_faint_single_counter_does_not_mean_unwinnable(self):
        team = [
            {"species_id": "quagsire", "fast_move": "MUD_SHOT",
             "charged_moves": ["AQUA_TAIL", "STONE_EDGE"]},
            {"species_id": "melmetal", "fast_move": "THUNDER_SHOCK",
             "charged_moves": ["DOUBLE_IRON_BASH", "DYNAMIC_PUNCH"]},
            {"species_id": "whimsicott", "fast_move": "FAIRY_WIND",
             "charged_moves": ["SEED_BOMB", "MOONBLAST"]},
        ]
        report = self.audit(team=team, threats=["ninetales_shadow"])
        row = report["threats"][0]
        self.assertEqual(row["sole_super_effective_answer_if_any"], "quagsire")
        self.assertEqual(row["super_effective_answer_count"], 1)
        self.assertIn("NOT a 1v1 winner", row["note"])
        self.assertFalse(report["eligible_for_strategic_ranking"])

    def test_multiple_answers_are_counted_without_win_claims(self):
        report = self.audit(threats=["quagsire", "charjabug", "umbreon"])
        rows = {x["species_id"]: x for x in report["threats"]}
        self.assertEqual(rows["quagsire"]["super_effective_charged_answers"],
                         ["electrode_hisuian"])
        self.assertEqual(rows["charjabug"]["super_effective_charged_answers"],
                         ["dunsparce"])
        self.assertTrue(rows["umbreon"]["no_super_effective_charged_option"])
        self.assertFalse(report["opponent_population_weights_used"])
        self.assertFalse(report["full_3v3_simulations_run"])
        self.assertFalse(report["ownership_overlay_loaded"])
        self.assertFalse(report["live_format_legality_verified"])
        self.assertNotIn("predicted_win_rate", report)

    def test_exact_ivs_change_cmp_and_are_not_marked_as_owned(self):
        aggressive = fast_team()
        aggressive[0]["ivs"] = [6, 14, 5]
        bulkier = fast_team()
        bulkier[0]["ivs"] = [1, 12, 14]
        a = self.audit(team=aggressive, threats=["feraligatr"])
        b = self.audit(team=bulkier, threats=["feraligatr"])
        self.assertEqual(a["threats"][0]["members"][0]
                         ["cmp_vs_published_opponent_reference"], "wins")
        self.assertEqual(b["threats"][0]["members"][0]
                         ["cmp_vs_published_opponent_reference"], "loses")
        self.assertEqual(b["threats"][0]["members"][0]
                         ["cmp_across_opposing_attack_range"], "uncertain")
        self.assertEqual(a["team"][0]["reference_or_explicit_stats"]["cp"], 1500)
        self.assertEqual(b["team"][0]["reference_or_explicit_stats"]["cp"], 1492)
        self.assertEqual(b["team"][0]["stats_origin"],
                         "explicit_ivs_max_cp_level")
        self.assertFalse(a["ownership_overlay_loaded"])

    def test_cmp_certainty_uses_the_full_attack_range(self):
        self.assertEqual(attack_priority(121.01, (119, 121)), "own_first")
        self.assertEqual(attack_priority(118.99, (119, 121)), "opponent_first")
        self.assertEqual(attack_priority(121, (119, 121)), "uncertain")
        self.assertEqual(attack_priority(120, (120, 120)), "uncertain")

    def test_dynamic_opponent_refuses_unverified_damage_output(self):
        report = self.audit(threats=["mimikyu"])
        row = report["threats"][0]
        self.assertTrue(row["dynamic_mechanics_unverified"])
        self.assertIsNone(row["members"][0]["charged"][0]
                          ["reference_neutral_stage_unshielded_damage"])
        self.assertEqual(row["opponent_moves_equipped"], "unknown")
        self.assertEqual(row["opponent_ivs_origin"],
                         "pvpoke_published_reference")
        self.assertIsNone(row["members"][0]["cmp_vs_published_opponent_reference"])

    def test_audit_cannot_accept_normal_and_shadow_same_species(self):
        team = fast_team()
        team[1] = {"species_id": "feraligatr_shadow", "fast_move": "SHADOW_CLAW",
                   "charged_moves": ["HYDRO_CANNON", "ICE_BEAM"]}
        with self.assertRaisesRegex(ValueError, "Pokedex"):
            self.audit(team=team, threats=["quagsire"])

    def test_threat_reference_below_source_floor_is_not_accepted(self):
        raw = copy.deepcopy(self.catalog.raw)
        next(p for p in raw["pokemon"] if p["speciesId"] == "quagsire")["levelFloor"] = 50
        with self.assertRaisesRegex(ValueError, "opponent reference"):
            audit_team_request(Catalog(raw), request(threats=["quagsire"]))

    def test_native_stages_do_not_produce_ordinary_damage_or_cmp_claims(self):
        raw = copy.deepcopy(self.catalog.raw)
        next(p for p in raw["pokemon"] if p["speciesId"] == "quagsire")["nativeStatBuffs"] = [0, -1]
        row = audit_team_request(Catalog(raw), request(threats=["quagsire"]))["threats"][0]
        self.assertTrue(row["dynamic_mechanics_unverified"])
        self.assertIsNone(row["members"][0]["charged"][0]["reference_neutral_stage_unshielded_damage"])
        self.assertIsNone(row["members"][0]["cmp_vs_published_opponent_reference"])

    def test_rejects_malformed_and_unverified_input(self):
        invalid = [
            {**request(), "cp_cap": 2500},
            {**request(), "cp_cap": True},
            {**request(), "format_id": ""},
            {**request(), "fake_win_probability": 0.95},
            {**request(), "team": fast_team()[:2]},
            {**request(), "team": [fast_team()[0]] * 3},
            {**request(), "threats": ["fake_species"]},
            {**request(), "threats": ["charjabug", "charjabug"]},
            {**request(), "threats": []},
            {**request(), "team": [
                {**fast_team()[0], "ivs": [True, 3, 14]},
                *fast_team()[1:],
            ]},
            {**request(), "team": [
                {**fast_team()[0], "fast_move": "FIRE_SPIN"},
                *fast_team()[1:],
            ]},
            {**request(), "team": [
                {**fast_team()[0],
                 "charged_moves": ["WILD_CHARGE", "WILD_CHARGE"]},
                *fast_team()[1:],
            ]},
        ]
        for case in invalid:
            with self.subTest(case=case), self.assertRaises(ValueError):
                audit_team_request(self.catalog, case)


if __name__ == "__main__":
    unittest.main()


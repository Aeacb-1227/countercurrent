"""Regression tests for ordinary Mega forms and Mega Halloween eligibility.

Source form stats and normal two-charge moves work in the existing simulator.
Source-declared Mega+ attacks use the connected additional-attack route.
"""
from copy import deepcopy
import unittest

from countercurrent.catalog import Catalog, load_reference_cpm, representative_stats
from countercurrent.experiments import (experiment_request, modeled_member, parse_team,
                                        search_candidates)
from countercurrent.rulesets import is_mega_form, ruleset_preflight
from test_experiments import request


GENGAR = {"species_id": "gengar_mega", "fast_move": "SHADOW_CLAW",
          "charged_moves": ["SHADOW_PUNCH", "SHADOW_BALL"]}
SABLEYE = {"species_id": "sableye_mega", "fast_move": "SHADOW_CLAW",
           "charged_moves": ["FOUL_PLAY", "DRAIN_PUNCH"]}
BEEDRILL = {"species_id": "beedrill_mega", "fast_move": "POISON_JAB",
            "charged_moves": ["X_SCISSOR", "DRILL_RUN"]}
CLODSIRE = {"species_id": "clodsire", "fast_move": "POISON_STING",
            "charged_moves": ["EARTHQUAKE", "STONE_EDGE"]}
TINKATON = {"species_id": "tinkaton", "fast_move": "FAIRY_WIND",
            "charged_moves": ["GIGATON_HAMMER", "BULLDOZE"]}


class MegaRulesetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def halloween(self):
        raw = request()
        raw["format_id"] = "mega-halloween-cup-hypothesis"
        raw["ruleset_id"] = "mega_halloween_1500_v1"
        raw["team"] = [deepcopy(GENGAR), deepcopy(CLODSIRE), deepcopy(TINKATON)]
        raw["scenarios"] = [{"id": "hypothetical-mega-mirror",
                             "team": deepcopy(raw["team"]), "basis": "hypothesis"}]
        raw["max_candidates"] = 1
        return raw

    def test_source_tags_are_mega_identity_not_generic_special_rejection(self):
        self.assertTrue(is_mega_form(self.catalog.species["gengar_mega"]))
        self.assertTrue(is_mega_form(self.catalog.species["beedrill_mega"]))
        self.assertFalse(is_mega_form(self.catalog.species["gengar"]))
        rules = ruleset_preflight(self.halloween(), catalog=self.catalog)
        self.assertEqual(rules["maximum_megas_per_team"], 1)
        self.assertEqual(rules["allowed_types"], ["bug", "dark", "fairy", "ghost", "poison"])
        self.assertTrue(rules["mega_plus_special_move_route_supported"])

    def test_ordinary_leagues_still_reject_mega_forms(self):
        raw = request()
        raw["team"][0] = deepcopy(GENGAR)
        with self.assertRaisesRegex(ValueError, "Mega forms in a non-Mega ruleset"):
            experiment_request(self.catalog, raw)
        for label in ("great-mega-hypothesis", "mega-halloween-cup-hypothesis"):
            with self.subTest(label=label), self.assertRaisesRegex(ValueError, "Unsupported format"):
                ruleset_preflight({"format_id": label}, catalog=self.catalog)

    def test_native_engine_rejects_the_bundled_laic_names(self):
        for label in ("2026-go-laic", "go-laic", "laic", "2026golaic", "2026 GO LAIC Cup"):
            with self.subTest(label=label), self.assertRaisesRegex(ValueError, "Unsupported format"):
                ruleset_preflight({"format_id": label}, catalog=self.catalog)

    def test_mega_halloween_type_and_team_cap_apply_to_both_sides(self):
        good = self.halloween()
        bad_type = deepcopy(good)
        bad_type["team"][0] = {
            "species_id": "charizard_mega_x", "fast_move": "DRAGON_BREATH",
            "charged_moves": ["DRAGON_CLAW", "BLAST_BURN"]}
        with self.assertRaisesRegex(ValueError, "cup type restriction"):
            experiment_request(self.catalog, bad_type)
        bad_team = deepcopy(good)
        bad_team["team"][1] = deepcopy(SABLEYE)
        with self.assertRaisesRegex(ValueError, "one Mega Evolution"):
            experiment_request(self.catalog, bad_team)
        bad_opponent = deepcopy(good)
        bad_opponent["scenarios"][0]["team"][1] = deepcopy(SABLEYE)
        with self.assertRaisesRegex(ValueError, "one Mega Evolution"):
            experiment_request(self.catalog, bad_opponent)
        with self.assertRaisesRegex(ValueError, "one Mega Evolution"):
            parse_team(self.catalog, [GENGAR, SABLEYE, CLODSIRE])

    def test_ordinary_two_attack_mega_plus_form_can_be_modeled(self):
        rules = ruleset_preflight(self.halloween(), catalog=self.catalog)
        from countercurrent.experiments import parse_build
        member = modeled_member(self.catalog, parse_build(self.catalog, BEEDRILL),
                                load_reference_cpm(), ruleset=rules)
        self.assertEqual(member.combatant.species_id, "beedrill_mega")
        ref = representative_stats(self.catalog.species["beedrill_mega"],
                                   load_reference_cpm(), "cp1500")
        self.assertLessEqual(ref.cp, 1500)
        self.assertEqual(len(member.charged), 3)
        self.assertIn("FELL_STINGER_PLUS", [move.move_id for move in member.charged])
        self.assertEqual(len(BEEDRILL['charged_moves']), 2)

    def test_explicit_small_search_space_does_not_count_two_mega_teams(self):
        raw = self.halloween()
        builds = [deepcopy(x) for x in (GENGAR, SABLEYE, CLODSIRE, TINKATON)]
        candidates, coverage = search_candidates(self.catalog, {
            "mode": "search", "format_id": raw["format_id"],
            "ruleset_id": raw["ruleset_id"], "max_candidates": 100,
            "candidate_builds": builds,
        })
        # Two normal forms + exactly one of the two Mega forms; six orders each.
        self.assertEqual(len(candidates), 12)
        self.assertEqual(coverage["modelable_ordered_team_hypotheses"], 12)
        self.assertTrue(coverage["exhaustive_in_declared_modelable_pool"])
        self.assertTrue(all(sum(is_mega_form(self.catalog.species[b.species_id])
                                for b in team) == 1 for team in candidates))

    def test_mega_experimental_battle_uses_regular_two_attack_route(self):
        raw = self.halloween()
        result = experiment_request(self.catalog, raw)
        self.assertEqual(result["ruleset"]["ruleset_id"], "mega_halloween_1500_v1")
        self.assertEqual(result["results"][0]["total_cells"], 2)
        self.assertEqual(result["results"][0]["resolved_cells"], 2)
        self.assertFalse(result["eligible_for_strategic_ranking"])

    def test_high_level_mega_is_temporarily_scaled_without_raising_owner_level(self):
        from countercurrent.catalog import battle_stats, best_legal_level
        from countercurrent.experiments import parse_build
        from research_engine.battle_state_core import SpecialMechanicRequired
        cpms = load_reference_cpm()
        rules = ruleset_preflight(self.halloween(), catalog=self.catalog)
        build = parse_build(self.catalog, {**GENGAR, "ivs": [15, 15, 15], "level": 50})
        raw_stats = battle_stats(self.catalog.species["gengar_mega"], (15, 15, 15), 50, cpms)
        self.assertGreater(raw_stats.cp, 1500)
        effective = best_legal_level(self.catalog.species["gengar_mega"],
                                      (15, 15, 15), cpms, cp_cap=1500, max_level=50)
        self.assertIsNotNone(effective)
        self.assertLessEqual(effective.cp, 1500)
        self.assertLess(effective.level, 50)
        member = modeled_member(self.catalog, build, cpms, ruleset=rules)
        self.assertEqual(member.combatant.attack, effective.attack)
        self.assertEqual(member.combatant.defense, effective.defense)
        self.assertEqual(member.combatant.max_hp, effective.hp)
        self.assertEqual(build.level, 50)  # Original team specimen is unchanged.
        self.assertEqual(rules["mega_temporary_cp_scaling_model"],
                         "highest_half_level_at_or_below_cap_hypothesis")
        # Ordinary Pokémon are not downscaled merely because a Mega is eligible.
        normal = parse_build(self.catalog, {**CLODSIRE, "ivs": [15, 15, 15], "level": 50})
        with self.assertRaises(SpecialMechanicRequired):
            modeled_member(self.catalog, normal, cpms, ruleset=rules)

    def test_generic_mega_great_and_ultra_scopes(self):
        for label, identity, cap in [
            ("great-mega-hypothesis", "mega_great_1500_v1", 1500),
            ("ultra-mega-hypothesis", "mega_ultra_2500_v1", 2500),
        ]:
            rules = ruleset_preflight({"format_id": label, "ruleset_id": identity},
                                      catalog=self.catalog)
            self.assertEqual(rules["cp_cap"], cap)
            self.assertTrue(rules["mega_allowed"])


if __name__ == "__main__":
    unittest.main()

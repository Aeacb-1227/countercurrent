"""Scoped regression tests for the 2026 Mega Halloween research ruleset.

These establish code/fixture consistency, not real Niantic CP-downscale parity
or independently observed battle outcomes.
"""
import unittest
from datetime import datetime

from countercurrent.catalog import Catalog, battle_stats, load_reference_cpm
from countercurrent.experiments import (
    experiment_request, make_side, modeled_member, parse_build, parse_team,
    search_candidates, source_pool,
)
from countercurrent.official_formats import format_window
from countercurrent.rulesets import ruleset_preflight
from research_engine.battle_state_core import SpecialMechanicRequired


RULES = {"format_id": "Mega Halloween Cup", "ruleset_id": "mega_halloween_1500_v1"}


def build(species, fast, *charge, **extra):
    return dict(species_id=species, fast_move=fast, charged_moves=list(charge), **extra)


MEGA_SABLEYE = build("sableye_mega", "SHADOW_CLAW", "FOUL_PLAY", "DAZZLING_GLEAM")
MEGA_GRENINJA = build("greninja_mega", "WATER_SHURIKEN", "BRUTAL_SWING", "HYDRO_CANNON")
MIMIKYU = build("mimikyu", "SHADOW_CLAW", "SHADOW_SNEAK", "PLAY_ROUGH")
FORRETRESS = build("forretress", "VOLT_SWITCH", "SAND_TOMB", "ROCK_TOMB")
TINKATON = build("tinkaton", "FAIRY_WIND", "GIGATON_HAMMER", "BULLDOZE")
CLODSIRE = build("clodsire", "POISON_STING", "EARTHQUAKE", "STONE_EDGE")


class MegaHalloweenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()
        cls.cpms = load_reference_cpm()
        cls.rules = ruleset_preflight(RULES, catalog=cls.catalog)

    def test_live_format_label_is_not_treated_as_ordinary_great(self):
        self.assertEqual(self.rules["cp_cap"], 1500)
        self.assertTrue(self.rules["mega_forms_supported"])
        self.assertEqual(self.rules["mega_limit_per_team"], 1)
        self.assertEqual(set(self.rules["cup_allowed_types"]),
                         {"bug", "dark", "fairy", "ghost", "poison"})
        with self.assertRaisesRegex(ValueError, "Unsupported format"):
            ruleset_preflight({"format_id": "Mega Halloween Cup"}, catalog=self.catalog)
        with self.assertRaisesRegex(ValueError, "Unsupported format"):
            ruleset_preflight({"format_id": "ordinary research",
                               "ruleset_id": "mega_halloween_1500_v1"}, catalog=self.catalog)

    def test_mega_and_cup_filters_apply_to_own_and_opponent_teams(self):
        parse_team(self.catalog, [MEGA_SABLEYE, MIMIKYU, FORRETRESS])
        with self.assertRaisesRegex(ValueError, "one Mega"):
            parse_team(self.catalog, [MEGA_SABLEYE, MEGA_GRENINJA, MIMIKYU])
        with self.assertRaisesRegex(ValueError, "outside Mega Halloween Cup types"):
            modeled_member(self.catalog,
                           parse_build(self.catalog, build("charizard", "FIRE_SPIN", "BLAST_BURN")),
                           self.cpms, ruleset=self.rules)
        with self.assertRaisesRegex(ValueError, "Mega forms unsupported"):
            modeled_member(self.catalog, parse_build(self.catalog, MEGA_SABLEYE),
                           self.cpms, ruleset=ruleset_preflight({"format_id": "great-hypothesis"}, catalog=self.catalog))

    def test_source_pool_preserves_megas_and_excludes_non_halloween(self):
        names = ["sableye_mega", "greninja_mega", "mimikyu", "charizard"]
        groups, census = source_pool(self.catalog, names, ruleset=self.rules)
        loaded = {row["species_id"]: row for row in census}
        self.assertGreater(loaded["sableye_mega"]["modelable_loadouts"], 0)
        self.assertGreater(loaded["greninja_mega"]["modelable_loadouts"], 0)
        self.assertEqual(loaded["charizard"]["modelable_loadouts"], 0)
        self.assertIn("outside_mega_halloween_types", loaded["charizard"]["exceptions"])
        greninja = [v for choices in groups.values() for v in choices
                    if v.species_id == "greninja_mega"]
        self.assertTrue(any(x.mega_level == 4 for x in greninja))
        self.assertTrue(any(x.mega_level is None for x in greninja))

    def test_super_max_bonus_and_strict_third_move_contract(self):
        specimen = build("greninja_mega", "WATER_SHURIKEN",
                         "BRUTAL_SWING", "HYDRO_CANNON",
                         ivs=[4, 11, 15], level=12.5, mega_level=4)
        member = modeled_member(self.catalog, parse_build(self.catalog, specimen),
                                self.cpms, ruleset=self.rules)
        exact = battle_stats(self.catalog.species["greninja_mega"],
                             (4, 11, 15), 14.5, self.cpms)
        self.assertEqual(member.combatant.attack, exact.attack)
        self.assertEqual(member.combatant.hp, exact.hp)
        self.assertEqual(len(member.charged), 3)
        self.assertEqual(member.charged[-1].move_id, "SURF_PLUS")
        self.assertTrue(member.charged[-1].is_mega_move)
        self.assertAlmostEqual(member.charged[-1].power,
                               self.catalog.moves["SURF_PLUS"]["power"])
        self.assertAlmostEqual(member.mega_move_multiplier, 1.3)
        self.assertTrue(member.mega_third_enabled)
        ordinary_mega = modeled_member(self.catalog,
            parse_build(self.catalog, MEGA_GRENINJA), self.cpms, ruleset=self.rules)
        self.assertTrue(ordinary_mega.mega_third_enabled)
        self.assertEqual(ordinary_mega.charged[-1].move_id, "SURF_PLUS")
        self.assertAlmostEqual(ordinary_mega.charged[-1].power,
                               self.catalog.moves["SURF_PLUS"]["power"])
        self.assertAlmostEqual(ordinary_mega.mega_move_multiplier, 1.2)
        self.assertEqual(len(modeled_member(
            self.catalog, parse_build(self.catalog, MEGA_SABLEYE),
            self.cpms, ruleset=self.rules).charged), 2)
        with self.assertRaisesRegex(ValueError, "Super Max"):
            parse_build(self.catalog, dict(MEGA_SABLEYE, mega_level=4))
        with self.assertRaisesRegex(ValueError, "mega_level"):
            parse_build(self.catalog, dict(MIMIKYU, mega_level=4))
        # An explicitly over-levelled specimen cannot bypass the CP cap.
        with self.assertRaises(SpecialMechanicRequired):
            modeled_member(self.catalog, parse_build(self.catalog, dict(specimen, level=50)),
                           self.cpms, ruleset=self.rules)

    def test_finite_search_space_never_places_two_megas(self):
        builds = [MEGA_SABLEYE, MEGA_GRENINJA, MIMIKYU, FORRETRESS]
        teams, coverage = search_candidates(self.catalog, {
            **RULES, "candidate_builds": builds, "max_candidates": 50,
        })
        self.assertEqual(coverage["modelable_ordered_team_hypotheses"], 12)
        self.assertTrue(coverage["exhaustive_in_declared_modelable_pool"])
        self.assertEqual(len(teams), 12)
        self.assertTrue(all(
            sum("mega" in self.catalog.species[b.species_id].get("tags", ())
                for b in team) == 1 for team in teams
        ))

    def test_balanced_search_does_not_starve_at_two_unseen_megas(self):
        # The first balanced candidate uses both non-Mega forms and one Mega.
        # A naive minimum-exposure sampler then only sees another unused Mega
        # and cannot legally fill the remaining two slots; it must reuse
        # already exposed non-Mega partners for subsequent team hypotheses.
        teams, coverage = search_candidates(self.catalog, {
            **RULES, "candidate_builds":
                [MEGA_SABLEYE, MEGA_GRENINJA, MIMIKYU, FORRETRESS],
            "max_candidates": 8, "sampling": "balanced", "search_seed": 27,
        })
        self.assertEqual(len(teams), 8)
        self.assertEqual(coverage["modelable_ordered_team_hypotheses"], 12)
        used = {b.species_id for team in teams for b in team}
        self.assertIn("sableye_mega", used)
        self.assertIn("greninja_mega", used)
        self.assertTrue(all(
            sum("mega" in self.catalog.species[b.species_id].get("tags", ())
                for b in team) == 1 for team in teams
        ))

    def test_battle_cell_uses_mega_form_and_halloween_rules(self):
        request = {
            **RULES, "mode": "review",
            "team": [MEGA_SABLEYE, MIMIKYU, FORRETRESS],
            "scenarios": [{"id": "declared_probe", "basis": "hypothesis",
                           "team": [MEGA_GRENINJA, TINKATON, CLODSIRE]}],
            "own_policies": ["protect_cheap"],
            "opponent_policies": ["protect_cheap"],
            "seeds": [0], "max_candidates": 1, "max_battles": 2,
        }
        report = experiment_request(self.catalog, request)
        self.assertEqual(report["ruleset"]["ruleset_id"], RULES["ruleset_id"])
        self.assertEqual(report["results"][0]["resolved_cells"], 2)
        self.assertFalse(report["eligible_for_strategic_ranking"])

    def test_dst_boundaries_for_published_rotation(self):
        on_oct_27 = format_window(datetime.fromisoformat("2026-10-27T20:00:00+00:00"))
        self.assertIn("mega_halloween", [x["format_id"] for x in on_oct_27["formats"]])
        before_nov_3 = format_window(datetime.fromisoformat("2026-11-03T20:59:59+00:00"))
        self.assertIn("mega_halloween", [x["format_id"] for x in before_nov_3["formats"]])
        with self.assertRaisesRegex(ValueError, "Unreviewed schedule"):
            format_window(datetime.fromisoformat("2026-11-03T21:00:00+00:00"))


if __name__ == "__main__":
    unittest.main()

import json
import tempfile
import unittest
from pathlib import Path
from countercurrent.catalog import (
    Catalog, battle_stats, best_legal_level, cpm_for, load_reference_cpm,
    representative_stats,
)

class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()
        cls.cpms = load_reference_cpm()

    def test_pinned_snapshot_shape(self):
        source = Catalog.pinned(source_only=True)
        self.assertEqual(len(source.species), 1753)
        self.assertEqual(len(source.moves), 357)
        self.assertGreater(len(self.catalog.species), len(source.species))
        self.assertEqual(len(self.cpms), 109)

    def test_species_with_elite_coverage_is_not_filtered_out(self):
        options = self.catalog.move_sets("melmetal")
        self.assertEqual(len(options), 21)  # 7 choose 2 with one fast move
        self.assertTrue(any("DOUBLE_IRON_BASH" in set(x.elite_moves) for x in options))

    def test_legacy_fast_moves_are_discoverable_and_marked(self):
        options = self.catalog.move_sets("grimer")
        acid_sets = [x for x in options if x.fast_move == "ACID"]
        self.assertTrue(acid_sets)
        self.assertTrue(all("ACID" in x.legacy_moves for x in acid_sets))
        self.assertTrue(all("ACID" not in x.elite_moves for x in acid_sets))

    def test_dynamic_extra_move_is_not_an_ordinary_charged_slot(self):
        p = self.catalog.species["beedrill_mega"]
        self.assertIn("FELL_STINGER_PLUS", p["extraChargedMoves"])
        sets = self.catalog.move_sets("beedrill_mega")
        self.assertTrue(sets)
        self.assertTrue(all("FELL_STINGER_PLUS" not in x.charged_moves for x in sets))
        self.assertTrue(all("FELL_STINGER_PLUS" in x.dynamic_extra_moves for x in sets))

    def test_dynamic_form_is_flagged(self):
        options = self.catalog.move_sets("cramorant")
        self.assertTrue(all(x.form_change for x in options))

    def test_unreleased_source_data_does_not_become_a_playable_assumption(self):
        self.assertTrue(self.catalog.move_sets("pecharunt"))
        self.assertFalse(self.catalog.move_sets("pecharunt", source_released_only=True))

    def test_cramorant_reference_spread_exact_cp(self):
        x = self.catalog.species["cramorant"]
        s = representative_stats(x, self.cpms)
        self.assertEqual((s.level, s.ivs, s.cp, s.hp), (26, (5, 15, 13), 1498, 126))
        self.assertGreater(s.attack, 120)
        self.assertLessEqual(s.cp, 1500)

    def test_explicit_ivs_find_highest_level_under_cap(self):
        p = self.catalog.species["cramorant"]
        s = best_legal_level(p, (6, 14, 13), self.cpms, cp_cap=1500, max_level=50)
        self.assertIsNotNone(s)
        self.assertLessEqual(s.cp, 1500)
        if s.level < 50:
            nxt = battle_stats(p, (6,14,13), s.level + .5, self.cpms)
            self.assertGreater(nxt.cp, 1500)

    def test_cp_only_level_search_matches_complete_stat_scan(self):
        p = self.catalog.species["talonflame"]
        for ivs in ((0, 0, 0), (4, 6, 14), (15, 15, 15)):
            levels = [battle_stats(p, ivs, half / 2, self.cpms) for half in range(3, 102)]
            for cap in (10, 500, 1500, 2500, levels[40].cp - 1, levels[40].cp):
                with self.subTest(ivs=ivs, cap=cap):
                    expected = next((s for s in reversed(levels) if s.cp <= cap), None)
                    self.assertEqual(best_legal_level(p, ivs, self.cpms, cp_cap=cap,
                                                      min_level=1.5, max_level=50.5), expected)

    def test_reject_bad_ivs_and_levels(self):
        p = self.catalog.species["altaria"]
        with self.assertRaises(ValueError):
            battle_stats(p, (16, 0, 0), 20, self.cpms)
        with self.assertRaises(ValueError):
            battle_stats(p, (0, 0, 0), 20.1, self.cpms)
        with self.assertRaises(ValueError):
            cpm_for(56, self.cpms)

    def test_roundoff_on_either_side_of_a_half_level_uses_the_same_stats(self):
        pokemon = self.catalog.species["altaria"]
        ivs = (10, 12, 14)
        expected = battle_stats(pokemon, ivs, 24.5, self.cpms)
        for level in (24.5 - 1e-10, 24.5 + 1e-10):
            with self.subTest(level=level):
                self.assertEqual(cpm_for(level, self.cpms), cpm_for(24.5, self.cpms))
                self.assertEqual(battle_stats(pokemon, ivs, level, self.cpms), expected)

    def test_source_level_floor_cannot_be_overridden(self):
        p = self.catalog.species["darkrai"]
        self.assertGreater(p["levelFloor"],1)
        with self.assertRaisesRegex(ValueError,"cannot override"):
            best_legal_level(p,(0,0,0),self.cpms,min_level=1)

    def test_explicit_stricter_floor_is_permitted(self):
        p = self.catalog.species["cramorant"]
        calculated = best_legal_level(p,(0,0,0),self.cpms,min_level=25)
        self.assertIsNotNone(calculated)
        self.assertGreaterEqual(calculated.level,25)

    def test_under_cap_no_feasible_power_up(self):
        p = self.catalog.species["melmetal"]
        self.assertIsNone(best_legal_level(p, (15,15,15), self.cpms, cp_cap=10, min_level=15))


    def test_rejects_nan_infinite_and_malformed_reference_cpms(self):
        payload = json.loads(
            (Path(__file__).resolve().parents[1] /
             "data/reference/cpms_pvpoke.json").read_text(encoding="utf-8")
        )
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "cpms.json"
            for corrupt in (float("nan"), float("inf"), float("-inf"), True):
                with self.subTest(corrupt=corrupt):
                    edited = {**payload, "values": list(payload["values"])}
                    edited["values"][42] = corrupt
                    target.write_text(json.dumps(edited))
                    with self.assertRaisesRegex(ValueError, "Invalid CP multiplier"):
                        load_reference_cpm(target)
            for invalid_length in (108, 110):
                with self.subTest(length=invalid_length):
                    edited = {**payload, "values": list(payload["values"])[:invalid_length]}
                    if invalid_length == 110:
                        edited["values"].extend([0.87])
                    target.write_text(json.dumps(edited))
                    with self.assertRaisesRegex(ValueError, "109 CP multipliers"):
                        load_reference_cpm(target)

    def test_best_buddy_level_51_uses_the_next_cpm_without_changing_ivs(self):
        species = self.catalog.species["mewtwo"]
        level_50 = battle_stats(species, (15, 15, 15), 50, self.cpms)
        level_51 = battle_stats(species, (15, 15, 15), 51, self.cpms)
        self.assertEqual(cpm_for(51, self.cpms), self.cpms[100])
        self.assertGreater(level_51.attack, level_50.attack)
        self.assertGreater(level_51.cp, level_50.cp)
        shadow = battle_stats(self.catalog.species["mewtwo_shadow"], (15, 15, 15), 50, self.cpms)
        self.assertEqual((shadow.cp, shadow.attack, shadow.defense, shadow.hp),
                         (level_50.cp, level_50.attack, level_50.defense, level_50.hp))

    def test_cp_uses_unrounded_stamina_while_battle_hp_is_floored(self):
        from math import floor, sqrt
        species = self.catalog.species["pidgeot"]
        stats = battle_stats(species, (0, 0, 0), 25.5, self.cpms)
        mul = self.cpms[49]
        raw_hp = species["baseStats"]["hp"] * mul
        attack = species["baseStats"]["atk"] * mul
        defense = species["baseStats"]["def"] * mul
        floored_hp_cp = max(10, floor(attack * sqrt(defense) * sqrt(stats.hp) / 10))
        unrounded_cp = max(10, floor(attack * sqrt(defense) * sqrt(raw_hp) / 10))
        self.assertEqual(stats.hp, max(10, floor(raw_hp)))
        self.assertNotEqual(stats.hp, raw_hp)
        self.assertEqual(stats.cp, unrounded_cp)
        self.assertNotEqual(stats.cp, floored_hp_cp)
        self.assertEqual(stats.stat_product, stats.attack * stats.defense * stats.hp)

    def test_ownership_is_not_in_catalog(self):
        for option in self.catalog.move_sets("altaria"):
            self.assertFalse(hasattr(option, "owned"))
            self.assertFalse(hasattr(option, "preferred"))

if __name__ == "__main__":
    unittest.main()

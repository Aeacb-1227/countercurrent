import unittest

from countercurrent.showcase import (
    XXL_BONUS,
    compare_specimens,
    get_form,
    score_specimen,
    search_forms,
)


class ShowcaseScoreTests(unittest.TestCase):
    def test_squirtle_reference_components(self):
        form = get_form("squirtle")
        self.assertEqual(form["mean_height_m"], 0.5)
        self.assertEqual(form["mean_weight_kg"], 9.0)
        self.assertAlmostEqual(form["max_height_class"], 1.75)
        self.assertAlmostEqual(form["max_weight_class"], 2.25)

        result = score_specimen(
            "squirtle", 0.84, 16.54, attack=7, defense=13, stamina=0, xxl=False,
        )
        breakdown = result["breakdown"]
        self.assertAlmostEqual(breakdown["height_points"], 768.0)
        # Community writeups round the 16.54 kg display example to 122.5.
        self.assertAlmostEqual(breakdown["weight_points"], 122.5, places=1)
        self.assertAlmostEqual(breakdown["weight_points"], ((16.54 / 9.0) / 2.25) * 150)
        self.assertAlmostEqual(breakdown["iv_points"], 20 / 45 * 50)
        self.assertEqual(breakdown["xxl_points"], 0.0)
        self.assertAlmostEqual(breakdown["total"], 768.0 + ((16.54 / 9.0) / 2.25) * 150 + 20 / 45 * 50)
        self.assertAlmostEqual(breakdown["total"], 912.7, places=1)

    def test_perfect_ivs_and_xxl_bonus(self):
        result = score_specimen("squirtle", 0.84, 16.54, iv_total=45, xxl=True)
        self.assertAlmostEqual(result["breakdown"]["iv_points"], 50.0)
        self.assertAlmostEqual(result["breakdown"]["xxl_points"], XXL_BONUS)
        self.assertAlmostEqual(XXL_BONUS, 7300 / 41)
        self.assertAlmostEqual(
            result["breakdown"]["total"],
            768.0 + ((16.54 / 9.0) / 2.25) * 150 + 50.0 + XXL_BONUS,
        )

    def test_regional_form_uses_its_own_baseline(self):
        kanto = get_form("sandshrew")
        alola = get_form("sandshrew_alolan")
        self.assertNotEqual(kanto["mean_height_m"], alola["mean_height_m"])
        self.assertNotEqual(kanto["mean_weight_kg"], alola["mean_weight_kg"])

        # The same absolute size is huge for Kanto Sandshrew and ordinary for Alolan.
        height, weight = 0.84, 16.54
        kanto_score = score_specimen("sandshrew", height, weight, iv_total=0, xxl=False)
        alola_score = score_specimen("sandshrew_alolan", height, weight, iv_total=0, xxl=False)
        self.assertGreater(kanto_score["breakdown"]["height_points"], alola_score["breakdown"]["height_points"])
        self.assertAlmostEqual(
            alola_score["breakdown"]["height_points"],
            ((height / alola["mean_height_m"]) / alola["max_height_class"]) * 800,
        )

    def test_blank_ivs_and_display_rounding_produce_a_range(self):
        result = score_specimen("squirtle", 0.84, 16.54, xxl=False)
        self.assertTrue(result["inputs"]["ivs_unknown"])
        self.assertIsNone(result["breakdown"]["total"])
        self.assertLess(result["score_range"]["low"], result["score_range"]["high"])
        known = score_specimen("squirtle", 0.84, 16.54, iv_total=20, xxl=False)
        self.assertGreaterEqual(known["score_range"]["low"], result["score_range"]["low"] - 1e-9)
        self.assertLessEqual(known["score_range"]["high"], result["score_range"]["high"] + 1e-9)

    def test_close_copies_can_flip_inside_rounding_range(self):
        comparison = compare_specimens("squirtle", [
            {"label": "A", "height_m": 0.84, "weight_kg": 16.54, "iv_total": 20, "xxl": False},
            {"label": "B", "height_m": 0.84, "weight_kg": 16.55, "iv_total": 18, "xxl": False},
        ])
        self.assertEqual(len(comparison["copies"]), 2)
        self.assertTrue(comparison["possible_flip"] or comparison["winner_label"] in {"A", "B"})

        clear = compare_specimens("squirtle", [
            {"label": "small", "height_m": 0.50, "weight_kg": 9.0, "iv_total": 45, "xxl": False},
            {"label": "xxl", "height_m": 0.84, "weight_kg": 16.54, "iv_total": 0, "xxl": True},
        ])
        self.assertEqual(clear["winner_label"], "xxl")
        self.assertFalse(clear["possible_flip"])

    def test_search_finds_forms_by_name_and_id(self):
        names = {row["id"] for row in search_forms("sandshrew")}
        self.assertIn("sandshrew", names)
        self.assertIn("sandshrew_alolan", names)
        self.assertEqual(search_forms("squirtle")[0]["id"], "squirtle")


if __name__ == "__main__":
    unittest.main()

import json
import tempfile
import unittest
from pathlib import Path

from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.classification_build import (
    battle_stats_for_shadow, class_scores, percentile, write_league,
)
from countercurrent.classification_loader import folder_for_cup, load_index, load_moveset_roles, load_species_stats
from countercurrent.cup_config import load_cup
from research_engine.pinned_pvpoke_scalars import SHADOW_ATTACK, SHADOW_DEFENSE


class ClassificationFormulaTests(unittest.TestCase):
    def test_percentile_counts_only_strictly_smaller_values(self):
        self.assertEqual(percentile(5, [1, 5, 5, 9]), 100 * 1 / 3)
        self.assertEqual(percentile(1, [1]), 50)

    def test_class_scores_match_the_written_formulas(self):
        scores = class_scores(80, 20, 30, 25)
        self.assertAlmostEqual(scores["glass_cannon_pct"], 80 * 80 / 100)
        self.assertAlmostEqual(scores["bulky_pct"], 20 * 20 / 100)
        self.assertAlmostEqual(scores["tank_pct"], 0.2 * 0.3 * 0.25 * 100)
        self.assertAlmostEqual(scores["balanced_pct"], 100 - 60)

    def test_shadow_multiplier_does_not_change_the_inputs_relationship(self):
        attack, defense, hp, product = battle_stats_for_shadow(100, 90, 120, True)
        self.assertAlmostEqual(attack, 100 * SHADOW_ATTACK)
        self.assertAlmostEqual(defense, 90 * SHADOW_DEFENSE)
        self.assertEqual(hp, 120)
        self.assertAlmostEqual(product, attack * defense * hp)

    def test_tiny_cup_writes_tables_the_loader_can_read(self):
        cup_body = {
            "cup_id": "tiny-class",
            "title": "Tiny classification cup",
            "league": "great",
            "cp_cap": 1500,
            "allow_shadows": True,
            "allow_megas": False,
            "rules": [{"op": "allow_species_ids", "ids": ["venusaur", "venusaur_shadow", "blastoise"]}],
            "sources": [{"title": "unit test", "url": "https://example.invalid/class"}],
            "observed_format_ids": [],
        }
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cup_path = root / "cup.json"
            cup_path.write_text(json.dumps(cup_body), encoding="utf-8")
            out = root / "classification" / "tiny"
            out.mkdir(parents=True)
            (out.parent / "index.json").write_text(json.dumps({"schema": 1, "leagues": {
                "tiny": {
                    "cup_id": "tiny-class",
                    "cup_file": "cup.json",
                    "cp_cap": 1500,
                    "species_stats": "species_stats.csv",
                    "moveset_roles": "moveset_roles.csv",
                    "dominated_movesets": "dominated_movesets.csv",
                }
            }}), encoding="utf-8")
            catalog = Catalog.pinned()
            manifest = write_league(
                catalog, load_cup(cup_path), load_reference_cpm(), out, cup_file="cup.json",
            )
            self.assertTrue(all(check["ok"] for check in manifest["checks"]))
            self.assertGreater(manifest["moveset_rows"], manifest["species_rows"])
            rows = load_species_stats("tiny-class", out.parent)
            self.assertEqual({row["species_id"] for row in rows},
                             {"venusaur", "venusaur_shadow", "blastoise"})
            shadow = next(row for row in rows if row["species_id"] == "venusaur_shadow")
            normal = next(row for row in rows if row["species_id"] == "venusaur")
            self.assertAlmostEqual(
                float(shadow["l50_battle_attack"]) / float(normal["l50_battle_attack"]),
                SHADOW_ATTACK,
            )
            roles = load_moveset_roles("tiny-class", out.parent)
            for role in roles:
                if role["species_id"] == "venusaur_shadow":
                    self.assertEqual(role["cmp_attack"], shadow["l50_attack"])
            self.assertEqual(load_index(out.parent)["schema"], 1)
            self.assertEqual(folder_for_cup("tiny-class", out.parent).name, "tiny")


if __name__ == "__main__":
    unittest.main()

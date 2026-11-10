import json
import tempfile
import unittest
from pathlib import Path

from countercurrent.exhaustive_search import run_exhaustive


class ExhaustiveSearchTests(unittest.TestCase):
    def test_tiny_cup_scores_teams_and_resumes(self):
        cup = {
            "cup_id": "tiny",
            "title": "Tiny test cup",
            "league": "great",
            "cp_cap": 1500,
            "allow_shadows": False,
            "allow_megas": False,
            "rules": [{
                "op": "allow_species_ids",
                "ids": ["venusaur", "blastoise", "charizard"],
            }],
            "sources": [{
                "title": "unit test roster",
                "url": "https://example.invalid/tiny",
                "retrieved": "2026-11-10",
            }],
            "observed_format_ids": [],
            "shield_scenarios": [[0, 0]],
            "team_model": {"strong_pool_size": 3, "top_teams": 3, "top_surprise_teams": 3},
        }
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cup_path = root / "cup.json"
            cup_path.write_text(json.dumps(cup), encoding="utf-8")
            meta = root / "meta"
            meta.mkdir()
            first = run_exhaustive(cup_path, root / "out", workers=1, meta_dir=meta)
            self.assertGreaterEqual(first["counts"]["loadouts_scored"], 3)
            self.assertGreaterEqual(first["counts"]["dominated_movesets_removed"], 1)
            self.assertTrue(first["best_teams"])
            self.assertEqual(len(first["best_teams"][0]["order"]), 3)
            self.assertTrue(first["confidence"]["not_a_ladder_win_rate"])
            self.assertIn("not a usage ranking", first["surprise_note"])
            second = run_exhaustive(cup_path, root / "out", workers=1, meta_dir=meta)
            self.assertEqual(second["counts"]["newly_scored"], 0)
            self.assertTrue((root / "out" / "summary.md").is_file())


if __name__ == "__main__":
    unittest.main()

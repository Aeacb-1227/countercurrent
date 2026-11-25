import json
import tempfile
import unittest
from unittest import mock
from pathlib import Path

from countercurrent.catalog import Catalog
from countercurrent import exhaustive_search
from countercurrent.exhaustive_search import run_exhaustive
from countercurrent.rulesets import is_mega_form


def _tiny_cup():
    return {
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


class ExhaustiveSearchTests(unittest.TestCase):
    def test_tiny_cup_scores_teams_and_resumes(self):
        cup = _tiny_cup()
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

    def test_changed_move_numbers_do_not_reuse_old_duel_scores(self):
        # A new Game Master can change a move's power without changing any
        # loadout id. The cache must refuse to reuse scores from the old data.
        cup = _tiny_cup()
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cup_path = root / "cup.json"
            cup_path.write_text(json.dumps(cup), encoding="utf-8")
            meta = root / "meta"
            meta.mkdir()
            catalog = Catalog.pinned()
            run_exhaustive(cup_path, root / "out", workers=1, meta_dir=meta, catalog=catalog)
            changed = catalog.snapshot()
            changed.moves["HYDRO_CANNON"]["power"] += 10
            self.assertIn("HYDRO_CANNON", changed.species["blastoise"]["chargedMoves"])
            with self.assertRaisesRegex(ValueError, "different cup, moveset list, or Game Master"):
                run_exhaustive(cup_path, root / "out", workers=1, meta_dir=meta, catalog=changed)
            # The same data still resumes without rescoring.
            again = run_exhaustive(cup_path, root / "out", workers=1, meta_dir=meta, catalog=catalog)
            self.assertEqual(again["counts"]["newly_scored"], 0)

    def test_changed_duel_engine_does_not_reuse_old_duel_scores(self):
        cup = _tiny_cup()
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cup_path = root / "cup.json"
            cup_path.write_text(json.dumps(cup), encoding="utf-8")
            meta = root / "meta"
            meta.mkdir()
            run_exhaustive(cup_path, root / "out", workers=1, meta_dir=meta)
            with mock.patch.object(exhaustive_search, "engine_fingerprint", return_value="edited-engine"):
                with self.assertRaisesRegex(ValueError, "different cup, moveset list, or Game Master"):
                    run_exhaustive(cup_path, root / "out", workers=1, meta_dir=meta)

    def test_custom_mega_cup_ranks_only_legal_trios(self):
        cup = _tiny_cup()
        cup["allow_megas"] = True
        cup["rules"][0]["ids"] = ["abomasnow_mega", "charizard_mega_y", "venomoth", "sandslash"]
        cup["team_model"]["strong_pool_size"] = 4
        catalog = Catalog.pinned()
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        cup_path = root / "cup.json"
        cup_path.write_text(json.dumps(cup), encoding="utf-8")
        result = run_exhaustive(cup_path, root / "out", catalog=catalog)
        self.assertEqual(len(result["best_teams"]), 2)
        for row in result["best_teams"] + result["surprise_teams"]:
            self.assertEqual(sum(is_mega_form(catalog.species[m["species_id"]]) for m in row["order"]), 1)


if __name__ == "__main__":
    unittest.main()

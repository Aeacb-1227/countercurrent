import json
import unittest
from pathlib import Path

from countercurrent.catalog import Catalog
from countercurrent.cup_config import eligible_species, load_cup, related_form_ids

ROOT = Path(__file__).resolve().parents[1]


class CupConfigTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def test_laic_bans_match_the_leek_duck_page(self):
        cup = load_cup(ROOT / "data/cups/2026-go-laic.json")
        self.assertEqual(cup.cp_cap, 1500)
        self.assertFalse(cup.allow_megas)
        self.assertIn("leekduck.com", cup.sources[0]["url"])
        kept, _counts = eligible_species(self.catalog, cup)
        ids = {pokemon["speciesId"] for pokemon in kept}
        for banned in (
            "chansey", "snorlax", "snorlax_shadow", "furret", "wobbuffet",
            "corsola_galarian", "kingdra", "medicham", "medicham_mega",
            "altaria", "altaria_shadow", "altaria_mega", "dusclops",
            "jellicent", "araquanid", "oranguru", "annihilape", "clodsire",
            "charizard", "mew", "mewtwo",
        ):
            self.assertNotIn(banned, ids, banned)
        self.assertIn("corsola", ids)
        self.assertIn("venusaur", ids)
        self.assertIn("venusaur_shadow", ids)
        self.assertTrue(any(pokemon.get("tags") and "shadow" in pokemon["tags"] for pokemon in kept))

    def test_open_great_league_keeps_non_megas(self):
        cup = load_cup(ROOT / "data/cups/open-great-league.json")
        kept, _counts = eligible_species(self.catalog, cup)
        ids = {pokemon["speciesId"] for pokemon in kept}
        self.assertIn("charizard", ids)
        self.assertNotIn("charizard_mega_x", ids)
        self.assertIn("altaria", ids)
        self.assertNotIn("altaria_mega", ids)

    def test_related_forms_do_not_cross_regions(self):
        ids = set(self.catalog.species)
        banned = related_form_ids("corsola", ids)
        self.assertIn("corsola", banned)
        self.assertNotIn("corsola_galarian", banned)

    def test_unknown_key_and_unknown_species_fail(self):
        with self.assertRaises(ValueError):
            load_cup_text({"cup_id": "x", "title": "X", "league": "great", "cp_cap": 1500,
                           "rules": [], "sources": [{"title": "t", "url": "https://example.invalid/t"}],
                           "popularity_cutoff": 1})
        cup_path_rules = {
            "cup_id": "x", "title": "X", "league": "great", "cp_cap": 1500,
            "rules": [{"op": "ban_species", "names": ["Not A Real Pokemon"]}],
            "sources": [{"title": "t", "url": "https://example.invalid/t"}],
        }
        path = Path(self.id().replace(".", "_") + ".json")
        # Use a temp file via load_cup after writing next to the test is unnecessary.
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "bad.json"
            target.write_text(json.dumps(cup_path_rules), encoding="utf-8")
            cup = load_cup(target)
            with self.assertRaises(ValueError):
                eligible_species(self.catalog, cup)


def load_cup_text(payload):
    import tempfile
    with tempfile.TemporaryDirectory() as folder:
        target = Path(folder) / "cup.json"
        target.write_text(json.dumps(payload), encoding="utf-8")
        return load_cup(target)


if __name__ == "__main__":
    unittest.main()

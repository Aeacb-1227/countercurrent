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

    def test_named_bans_cover_primal_and_purified_primal_forms(self):
        cup = load_cup_text({
            "cup_id": "primal-ban-fixture", "title": "Primal ban fixture",
            "league": "master", "cp_cap": 10000, "allow_megas": True,
            "rules": [{"op": "ban_species", "names": ["Kyogre", "Groudon"]}],
            "sources": [{"title": "Synthetic fixture", "url": "https://example.invalid/cup"}],
        })
        kept, _ = eligible_species(self.catalog, cup)
        ids = {pokemon["speciesId"] for pokemon in kept}
        for base in ("kyogre", "groudon"):
            for suffix in ("", "_shadow", "_purified", "_primal", "_primal_purified"):
                with self.subTest(form=base + suffix):
                    self.assertFalse(base + suffix in ids, f"{base + suffix} bypassed the named ban")
        self.assertIn("rayquaza_mega", ids)
        self.assertIn("zacian_crowned_sword", ids)
        self.assertIn("zamazenta_crowned_shield", ids)

    def test_little_cup_defaults_to_first_stage_and_can_explicitly_use_alternate_rules(self):
        payload = {"cup_id": "little", "title": "Little Cup", "league": "little", "cp_cap": 500,
                   "rules": [], "sources": [{"title": "Source", "url": "https://example.invalid/little"}]}
        standard = load_cup_text(payload)
        kept, counts = eligible_species(self.catalog, standard)
        ids = {pokemon["speciesId"] for pokemon in kept}
        self.assertIn("bulbasaur", ids)
        self.assertNotIn("ivysaur", ids)
        self.assertNotIn("shuckle", ids)
        self.assertGreater(counts["outside_little_evolution_rules"], 0)
        self.assertTrue(standard.as_public_dict()["little_first_stage_only"])

        variant = load_cup_text(dict(payload, little_first_stage_only=False))
        kept, _ = eligible_species(self.catalog, variant)
        ids = {pokemon["speciesId"] for pokemon in kept}
        self.assertIn("ivysaur", ids)
        self.assertIn("shuckle", ids)
        self.assertFalse(variant.as_public_dict()["little_first_stage_only"])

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
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "bad.json"
            target.write_text(json.dumps(cup_path_rules), encoding="utf-8")
            cup = load_cup(target)
            with self.assertRaises(ValueError):
                eligible_species(self.catalog, cup)

    def test_misspelled_rule_values_fail_instead_of_banning_nothing(self):
        base = {"cup_id": "x", "title": "X", "league": "great", "cp_cap": 1500,
                "sources": [{"title": "t", "url": "https://example.invalid/t"}]}
        for rule, message in (
            ({"op": "ban_types", "types": ["fariy"]}, "unknown types: fariy"),
            ({"op": "ban_tags", "tags": ["legendery"]}, "tags no Pokémon has: legendery"),
            ({"op": "allow_species_ids", "ids": ["venusaur", "venusuar"]}, "unknown species ids: venusuar"),
        ):
            with self.subTest(rule=rule["op"]):
                cup = load_cup_text(dict(base, rules=[rule]))
                with self.assertRaisesRegex(ValueError, message):
                    eligible_species(self.catalog, cup)
        # Correct spellings still work.
        cup = load_cup_text(dict(base, rules=[{"op": "ban_types", "types": ["fairy"]},
                                              {"op": "ban_tags", "tags": ["legendary"]}]))
        kept, counts = eligible_species(self.catalog, cup)
        self.assertGreater(counts["banned_type"], 0)
        self.assertGreater(counts["banned_tag"], 0)


def load_cup_text(payload):
    import tempfile
    with tempfile.TemporaryDirectory() as folder:
        target = Path(folder) / "cup.json"
        target.write_text(json.dumps(payload), encoding="utf-8")
        return load_cup(target)


if __name__ == "__main__":
    unittest.main()

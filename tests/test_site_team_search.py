"""Cache keys, resume, signature kits and exclusions for site team search."""

import tempfile
import time
import unittest
from pathlib import Path

from countercurrent.catalog import Catalog
from countercurrent.experiment_cache import ExperimentCache
from countercurrent.site_team_search import (
    cache_identity, collapse_key, latest_results, normalize_request,
    run_search, screening_kits, stage_key,
)
from countercurrent.catalog import load_reference_cpm
from countercurrent.rulesets import ruleset_preflight
from countercurrent.box import reference_kits


MASTER_FORMS = [
    "lugia", "kingambit", "dialga_origin", "palkia_origin",
    "kyogre", "yveltal", "giratina_origin",
]


class SiteTeamSearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned(season="daydream-destinations")
        cls.cpms = load_reference_cpm()
        cls.rules = ruleset_preflight(
            {"format_id": "master-mega-hypothesis", "ruleset_id": "mega_master_uncapped_v1"},
            catalog=cls.catalog)

    def request(self, **extra):
        payload = {
            "site_team_search": True,
            "format": "master-mega",
            "mode": "open",
            "exclusions": [],
            "finalists": 3,
            "forms": MASTER_FORMS,
            "skip_realistic": True,
            "sample": [
                {"team": ["lugia", "kingambit", "dialga_origin"], "weight": 3},
                {"team": ["palkia_origin", "yveltal", "giratina_origin"], "weight": 2},
                {"team": ["kyogre", "lugia", "yveltal"], "weight": 1},
            ],
        }
        payload.update(extra)
        return payload

    def test_normalize_rejects_unknown_format_and_finalist_count(self):
        with self.assertRaises(ValueError):
            normalize_request({"format": "jungle", "mode": "open"})
        with self.assertRaises(ValueError):
            normalize_request({"format": "master-mega", "finalists": 9})

    def test_cache_identity_changes_with_ruleset_meta_roster_and_exclusions(self):
        request = normalize_request(self.request())
        base = cache_identity(self.catalog, request, meta_sha256="a" * 64, roster_sha256="open")
        other_meta = cache_identity(self.catalog, request, meta_sha256="b" * 64, roster_sha256="open")
        other_roster = cache_identity(
            self.catalog, normalize_request(self.request(mode="owned")),
            meta_sha256="a" * 64, roster_sha256="c" * 64)
        excluded = cache_identity(
            self.catalog, normalize_request(self.request(exclusions=["mewtwo_mega_y"])),
            meta_sha256="a" * 64, roster_sha256="open")
        self.assertNotEqual(stage_key(base, "duel_screen"), stage_key(other_meta, "duel_screen"))
        self.assertNotEqual(stage_key(base, "result"), stage_key(other_roster, "result"))
        self.assertNotEqual(stage_key(base, "result"), stage_key(excluded, "result"))
        self.assertEqual(base["engine_sha256"], other_meta["engine_sha256"])
        great = cache_identity(
            self.catalog, normalize_request(self.request(format="great", forms=None)),
            meta_sha256="a" * 64, roster_sha256="open")
        self.assertNotEqual(base["ruleset_id"], great["ruleset_id"])

    def test_signature_kits_include_aeroblast_and_kowtow_cleave(self):
        kits = reference_kits("master")
        lugia = screening_kits(self.catalog, "lugia", kits, self.cpms, self.rules)
        kingambit = screening_kits(self.catalog, "kingambit", kits, self.cpms, self.rules)
        self.assertTrue(any("AEROBLAST" in build.charged_moves for build in lugia))
        self.assertTrue(any("KOWTOW_CLEAVE" in build.charged_moves for build in kingambit))

    def test_purified_and_ordinary_trios_share_a_collapse_key(self):
        ordinary = [
            {"species_id": "snorlax"}, {"species_id": "lugia"}, {"species_id": "kingambit"},
        ]
        purified = [
            {"species_id": "snorlax_purified"}, {"species_id": "lugia"}, {"species_id": "kingambit"},
        ]
        self.assertEqual(collapse_key(self.catalog, ordinary), collapse_key(self.catalog, purified))

    def test_search_resumes_from_cached_stages_and_honors_exclusions(self):
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            request = self.request(exclusions=["Yveltal"])
            with ExperimentCache(data_dir / "experiments.sqlite3") as cache:
                first = run_search(self.catalog, request, cache=cache, data_dir=data_dir)
                started = time.monotonic()
                second = run_search(self.catalog, request, cache=cache, data_dir=data_dir)
                resumed = time.monotonic() - started
            self.assertEqual(first["results"][0]["team"], second["results"][0]["team"])
            self.assertLess(resumed, 2.0)
            self.assertEqual(first["identity"], second["identity"])
            names = [member["species_id"] for row in first["results"] for member in row["team"]]
            self.assertNotIn("yveltal", names)
            self.assertTrue(first["results"][0]["team"][0]["marked_moves"])
            self.assertIn("fast_panel", first["results"][0])
            self.assertIsNone(first["results"][0]["realistic_panel"])
            saved = latest_results(data_dir, "master-mega", "open")
            self.assertEqual(saved["results"][0]["lead"], first["results"][0]["lead"])
            # Elite marks use * on Aeroblast or Kowtow when those kits win a slot.
            marked = [move for row in first["results"] for member in row["team"]
                      for move in member["marked_moves"]]
            self.assertTrue(any("*" in move for move in marked) or any(
                "AEROBLAST" in move or "KOWTOW_CLEAVE" in move for move in marked))

    def test_owned_mode_requires_saved_poke_genie_csv(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                run_search(self.catalog, self.request(mode="owned"), data_dir=Path(directory),
                           cache=None)


if __name__ == "__main__":
    unittest.main()

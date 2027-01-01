"""Cache keys, resume, signature kits and exclusions for site team search."""

import json
import tempfile
import time
import unittest
from pathlib import Path

from datetime import datetime
from zoneinfo import ZoneInfo

from countercurrent.catalog import Catalog
from countercurrent.season_schedule import schedule
from countercurrent.experiment_cache import ExperimentCache
from countercurrent.site_team_search import (
    _excluded, cache_identity, collapse_key, latest_results, normalize_request,
    run_search, screening_kits, stage_key,
)
from countercurrent.gbl_availability import is_unavailable
from countercurrent.cup_config import eligible_species, load_cup
from countercurrent.box import EXAMPLES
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
            normalize_request({"format": "mountain", "mode": "open"})
        jungle = normalize_request({"format": "jungle", "mode": "open"})
        self.assertEqual(jungle["ruleset_id"], "ordinary_great_1500_v1")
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
            self.catalog, normalize_request(self.request(exclusions=["yveltal"])),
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

    def test_exclusion_matching_is_exact(self):
        self.assertTrue(_excluded(self.catalog, "dunsparce", ["Dunsparce"]))
        self.assertFalse(_excluded(self.catalog, "dudunsparce", ["Dunsparce"]))
        self.assertTrue(_excluded(self.catalog, "mew", ["Mew"]))
        self.assertFalse(_excluded(self.catalog, "mewtwo", ["Mew"]))
        self.assertTrue(_excluded(self.catalog, "mewtwo_mega_y", ["Mega Mewtwo"]))
        master = normalize_request({"format": "master-mega", "mode": "open"})
        self.assertIn("mewtwo_mega_x", master["exclusions"])
        self.assertIn("mewtwo_mega_y", master["exclusions"])

    def test_reference_kits_match_current_pvpoke_great_league(self):
        kits = reference_kits("great")
        self.assertEqual(kits["clefable"]["fast_move"], "FAIRY_WIND")
        self.assertEqual(kits["clefable"]["charged_moves"], ["MYSTICAL_FIRE", "MOONBLAST"])
        self.assertEqual(kits["florges"]["charged_moves"], ["CHILLING_WATER", "MOONBLAST"])

    def test_screening_keeps_more_than_one_kit_family(self):
        kits = reference_kits("great")
        rules = ruleset_preflight(
            {"format_id": "great-hypothesis", "ruleset_id": "ordinary_great_1500_v1"},
            catalog=self.catalog)
        screened = screening_kits(self.catalog, "clefable", kits, self.cpms, rules)
        self.assertGreaterEqual(len(screened), 3)
        self.assertTrue(any(build.fast_move == "FAIRY_WIND" for build in screened))
        self.assertTrue(any("MYSTICAL_FIRE" in build.charged_moves for build in screened))

    def test_great_mega_sample_records_sources_and_observed_teams(self):
        from countercurrent.box import load_sample
        raw = json.loads((EXAMPLES / "great-mega.json").read_text())
        self.assertEqual(raw["schema"], "opponent-sample-v1")
        source_ids = {row["id"] for row in raw["sources"]}
        self.assertTrue({"battleflow", "gobattlelog", "x-morupika"} <= source_ids)
        self.assertEqual(raw["species_records"]["sableye_mega"], {"wins": 33, "losses": 34})
        teams = load_sample(EXAMPLES / "great-mega.json")
        observed = [row for row in teams if row.get("source") == "gobattlelog"]
        self.assertEqual(len(observed), 6)
        self.assertTrue(any(row.get("source") == "x-morupika" for row in teams))
        banned = {"mimikyu", "cramorant", "morpeko_full_belly", "minior_meteor"}
        for row in teams:
            ids = [item if isinstance(item, str) else item["species_id"] for item in row["team"]]
            self.assertTrue(banned.isdisjoint(ids))

    def test_unavailable_forms_and_cups_are_recognized(self):
        self.assertTrue(is_unavailable("mimikyu", self.catalog))
        self.assertTrue(is_unavailable("cramorant", self.catalog))
        self.assertTrue(is_unavailable("morpeko_full_belly", self.catalog))
        self.assertTrue(is_unavailable("minior_meteor", self.catalog))
        cup = load_cup(EXAMPLES / "cups" / "fighting.json")
        catch = load_cup(Path(__file__).resolve().parents[1] / "data" / "cups" / "mega-catch.json")
        self.assertTrue(catch.allow_megas)
        self.assertEqual(catch.cup_id, "mega-catch")
        eligible = {row["speciesId"] for row in eligible_species(self.catalog, cup)[0]}
        self.assertGreaterEqual(len(eligible), 80)
        self.assertIn("machamp", eligible)
        self.assertNotIn("lucario_mega", eligible)

    def test_schedule_uses_half_open_pacific_changeover(self):
        pacific = ZoneInfo("America/Los_Angeles")
        before = schedule(datetime(2027, 1, 5, 12, 59, tzinfo=pacific))
        after = schedule(datetime(2027, 1, 5, 13, 0, tzinfo=pacific))
        self.assertTrue(any(row["id"] == "great-mega" for row in before["current"]))
        self.assertFalse(any(row["id"] == "fighting" for row in before["current"]))
        self.assertTrue(any(row["id"] == "fighting" and row["supported"] for row in after["current"]))
        self.assertFalse(any(row["id"] == "ultra-mega" for row in after["current"]))
        late = schedule(datetime(2027, 1, 27, 15, 0, tzinfo=pacific))
        self.assertTrue(any(row["id"] == "great-mega" for row in late["current"]))
        february = schedule(datetime(2027, 2, 3, 15, 0, tzinfo=pacific))
        self.assertTrue(any(row["id"] == "master" for row in february["current"]))

    def test_owned_mode_requires_saved_poke_genie_csv(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                run_search(self.catalog, self.request(mode="owned"), data_dir=Path(directory),
                           cache=None)


if __name__ == "__main__":
    unittest.main()

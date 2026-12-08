import csv
from datetime import date
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from countercurrent.catalog import Catalog, battle_stats
from countercurrent.experiment_cache import ExperimentCache, canonical
from countercurrent.pokegenie_storage import Projections, private_path, read_scans
from countercurrent.storage_actions import analyze, assign_slots, search_groups
from countercurrent.storage_matchups import Matchups


class StorageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned(season="daydream-destinations")
        cls.projections = Projections(cls.catalog)
        cls.empty = Matchups(cls.projections, [], date(2026, 12, 8))

    def scans(self, *specs):
        stream = StringIO()
        columns = (
            "Index", "Name", "Form", "Pokemon", "Gender", "CP", "HP", "Atk IV",
            "Def IV", "Sta IV", "Level Min", "Level Max", "Name (G)", "Catch Date",
            "Quick Move", "Charge Move", "Shadow/Purified", "Favorite",
        )
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        for i, spec in enumerate(specs, 1):
            sid, ivs, level = spec
            record = self.catalog.species[sid]
            stats = battle_stats(record, ivs, level, self.projections.cpms)
            writer.writerow(dict(zip(columns, (
                i, record["speciesName"], "", record["dex"], "", stats.cp, stats.hp,
                *ivs, level - .5, level, "A different evolved name", "2026-11-25",
                "A fast move", "A charged move", "", "False",
            ))))
        stream.seek(0)
        return list(read_scans(stream))

    def test_branching_gender_mega_and_status(self):
        p = self.projections
        sites, issues = p.reachable("ralts", "male", (1, 2, 3))
        self.assertFalse(issues)
        self.assertTrue({"ralts", "kirlia", "gallade", "gardevoir", "gallade_mega"} <= set(sites))
        self.assertNotIn("gallade", p.reachable("ralts", "female", (1, 2, 3))[0])
        self.assertEqual(set(p.reachable("espurr", "female", (1, 2, 3))[0]),
                         {"espurr", "meowstic_female"})
        self.assertNotIn("charizard_mega_x_purified", p.reachable("charizard", None, (1, 2, 3))[0])
        self.assertIn("charizard_mega_x_purified",
                      p.reachable("charizard_purified", None, (1, 2, 3))[0])

    def test_exact_projection_ignores_league_name_and_reconciles_range(self):
        scan, = self.scans(("charmander", (0, 13, 15), 12))
        sid, levels, builds, issues = self.projections.project(scan)
        self.assertEqual((sid, levels, issues), ("charmander", (12,), ()))
        build = next(b for b in builds if b["species_id"] == "charizard"
                     and b["league"] == "Great League" and b["max_level"] == 50)
        stats = build["stats"]
        self.assertEqual(stats, battle_stats(self.catalog.species["charizard"], scan.ivs,
                                              stats.level, self.projections.cpms))
        self.assertLessEqual(stats.cp, 1500)
        self.assertGreater(battle_stats(self.catalog.species["charizard"], scan.ivs,
                                        stats.level + .5, self.projections.cpms).cp, 1500)

    def test_duplicate_protection_and_search_collision(self):
        scans = self.scans(("magikarp", (1, 2, 3), 10), ("magikarp", (1, 2, 3), 10),
                           ("magikarp", (0, 0, 0), 10), ("magikarp", (15, 15, 15), 10))
        rows = analyze(scans, self.projections, self.empty, {})
        self.assertEqual([row["action"] for row in rows], ["keep", "transfer", "keep", "keep"])
        searches = search_groups(scans, rows, "Bozo")
        self.assertEqual(set(searches["collision_indices"]), {"1", "2"})
        self.assertTrue(all(group["action"] != "transfer" for group in searches["groups"]))

    def test_protected_copy_can_be_untagged(self):
        scan, = self.scans(("garchomp", (15, 15, 15), 50))
        row, = analyze([scan], self.projections, self.empty, {"1": ["Great League"]})
        self.assertEqual((row["action"], row["league_tag"]), ("untag", "Great League"))

    def test_real_panel_reports_duel_and_damage_comparisons(self):
        panel = {"name": "Fixture", "source": "Synthetic unit test",
                 "observed_from": "2026-12-01", "observed_through": "2026-12-02",
                 "ruleset_id": "ordinary_great_1500_v1",
                 "opponents": [{"species_id": "caterpie", "ivs": [0, 0, 0], "level": 50,
                                "fast_move": "BUG_BITE", "charged_moves": ["STRUGGLE"]}]}
        matchups = Matchups(self.projections, [panel], date(2026, 12, 8))
        stats = self.projections.reference("talonflame", "Great League", 50)
        result = matchups.assess(stats, 50, matchups.panels[0])
        self.assertEqual(result["status"], "qualified")
        self.assertEqual(len(result["wins"]), 6)
        self.assertEqual(result["breakpoints"][0]["opponent"], "caterpie")
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "storage.sqlite"
            disk = ExperimentCache(path)
            try:
                first = Matchups(self.projections, [panel], date(2026, 12, 8), disk_cache=disk)
                self.assertEqual(canonical(first.assess(stats, 50, first.panels[0])), canonical(result))
                second = Matchups(self.projections, [panel], date(2026, 12, 8), disk_cache=disk)
                self.assertEqual(canonical(second.assess(stats, 50, second.panels[0])), canonical(result))
                self.assertEqual((disk.hits, disk.misses), (1, 1))
            finally:
                disk.close()

    def test_slot_two_needs_incremental_wins(self):
        def row(index, s, wins, cp):
            return {"index": index, "action": "keep", "issues": [], "league_tag": "Great League",
                    "scan_levels": (12,), "reason": "qualified",
                    "builds": [{"species_id": "altaria", "league": "Great League", "s_rank": s,
                                "stats": {"cp": cp}, "scan_levels": [12],
                                "matchups": [{"status": "qualified",
                                                                   "panel": "open", "wins": wins}]}]}
        rows = [row("1", True, [(0, 0, 0)], 1500), row("2", True, [(0, 0, 0)], 1499),
                row("3", False, [(0, 0, 0), (1, 0, 0)], 1497)]
        assign_slots(rows)
        self.assertEqual([tuple(s["slot"] for s in r["tested_slots"]) for r in rows],
                         [("main",), (), ("secondary",)])

    def test_rejects_checkout_paths(self):
        with self.assertRaises(ValueError):
            private_path("private/export.csv")

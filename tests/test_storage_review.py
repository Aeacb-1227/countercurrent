"""Hand-checked storage review cases from the January 2027 Poké Genie batch."""
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from countercurrent.catalog import battle_stats, load_reference_cpm
from countercurrent.live_catalog import load_dashboard_catalog
from countercurrent.pokegenie_storage import read_scans
from countercurrent.storage_review import RankTables, review_csv, search_matches
from countercurrent.storage_review_dashboard import build_dashboard, request_dashboard

HEADER = (
    "Index,Name,Form,Pokemon,Gender,CP,HP,Atk IV,Def IV,Sta IV,IV Avg,Level Min,Level Max,"
    "Quick Move,Charge Move,Charge Move 2,Scan Date,Catch Date,Weight,Height,Lucky,"
    "Shadow/Purified,Favorite,Dust,Rank % (G),Rank # (G),Stat Product (G),Dust Cost (G),"
    "Candy Cost (G),Name (G),Form (G),Sha/Pur (G),Rank % (U),Rank # (U),Stat Product (U),"
    "Dust Cost (U),Candy Cost (U),Name (U),Form (U),Sha/Pur (U),Rank % (L),Rank # (L),"
    "Stat Product (L),Dust Cost (L),Candy Cost (L),Name (L),Form (L),Sha/Pur (L),Marked for PvP use"
)


def scan_row(index, name, dex, gender, ivs, level, *, form="", lucky=0, status=0, moves=("", "", "")):
    catalog = load_dashboard_catalog()
    status_id = {1: "_shadow", 2: ""}.get(status, "")
    candidates = [sid for sid, record in catalog.species.items()
                  if record["dex"] == dex and sid.endswith(status_id) and "mega" not in sid]
    if form:
        form_key = form.casefold()
        named = [sid for sid in candidates if form_key in catalog.species[sid]["speciesName"].casefold()
                 or form_key in sid]
        if named:
            candidates = named
    if not candidates:
        candidates = [sid for sid, record in catalog.species.items() if record["dex"] == dex]
    sid = candidates[0]
    stats = battle_stats(catalog.species[sid], ivs, level, load_reference_cpm())
    return {
        "Index": str(index), "Name": name, "Form": form, "Pokemon": str(dex),
        "Gender": gender, "CP": str(stats.cp), "HP": str(stats.hp),
        "Atk IV": str(ivs[0]), "Def IV": str(ivs[1]), "Sta IV": str(ivs[2]),
        "Level Min": str(level), "Level Max": str(level), "Shadow/Purified": str(status),
        "Lucky": str(lucky), "Favorite": "0", "Quick Move": moves[0],
        "Charge Move": moves[1], "Charge Move 2": moves[2],
    }


def csv_from(rows):
    lines = [HEADER]
    columns = HEADER.split(",")
    for row in rows:
        lines.append(",".join(str(row.get(col, "")) for col in columns))
    return "\n".join(lines) + "\n"


class StorageReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_dashboard_catalog()
        cls.tables = RankTables(cls.catalog, load_reference_cpm())

    def test_example_ranks_match_the_hand_checked_batch(self):
        cases = [
            ("quagsire", (6, 14, 13), 1500, 316, 92.31),
            ("quagsire", (14, 15, 13), 1500, 1811, 55.81),
            ("quagsire", (14, 15, 13), 2500, 12, 99.73),
            ("glalie", (0, 11, 15), 1500, 8, 99.83),
            ("ninetales", (11, 15, 14), 2500, 2, 99.98),
            ("glalie_mega", (1, 9, 13), 1500, 30, 99.29),
        ]
        for species_id, ivs, cap, rank, percent in cases:
            row = self.tables.table(species_id, cap, 50)["ranks"][ivs]
            self.assertEqual(row["rank"], rank, species_id)
            self.assertAlmostEqual(row["rank_percent"], percent, places=2)

    def test_sample_decisions_and_level_caps(self):
        rows = [
            scan_row(3, "Snorunt", 361, "♀", (0, 11, 15), 11),
            scan_row(8, "Vulpix", 37, "♀", (11, 15, 14), 20, form="Normal"),
            scan_row(14, "Snorunt", 361, "♂", (1, 9, 13), 29),
            scan_row(26, "Quagsire", 195, "♀", (6, 14, 13), 28),
            scan_row(31, "Eevee", 133, "♂", (2, 7, 10), 1),
            scan_row(32, "Eevee", 133, "♀", (8, 15, 14), 17),
            scan_row(38, "Clefable", 36, "♀", (5, 13, 12), 23, form="Normal"),
            scan_row(90, "Quagsire", 195, "♂", (14, 15, 13), 26.5),
            scan_row(91, "Pikachu", 25, "", (15, 15, 15), 20),
            scan_row(92, "Caterpie", 10, "♂", (0, 0, 0), 3),
            scan_row(93, "Snorunt", 361, "", (0, 11, 15), 11),
        ]
        # Quagsire 14/15/13 at 26.5 may not be exactly the listed CP from the brief;
        # the rank check above is independent of the scan CP.
        report = review_csv(csv_from(rows), catalog=self.catalog)
        by_index = {copy["index"]: copy for copy in report["copies"]}

        female = by_index["3"]
        glalie = next(row for row in female["evaluations"] if row["species_id"] == "glalie" and row["league_id"] == "great")
        self.assertEqual(glalie["rank"], 8)
        self.assertAlmostEqual(glalie["rank_percent"], 99.83, places=2)
        self.assertIn(female["decision"], {"keep", "transfer", "edge"})
        self.assertTrue(female.get("evaluations"))

        vulpix = by_index["8"]
        ninetales = next(row for row in vulpix["evaluations"]
                         if row["species_id"] == "ninetales" and row["league_id"] == "ultra")
        self.assertEqual(ninetales["rank"], 2)
        self.assertAlmostEqual(ninetales["rank_percent"], 99.98, places=2)
        self.assertIn(vulpix["decision"], {"keep", "transfer", "edge"})
        self.assertTrue(any(row.get("practical") for row in vulpix["evaluations"] if row))

        male = by_index["14"]
        glalie = next(row for row in male["evaluations"] if row["species_id"] == "glalie" and row["league_id"] == "great")
        mega = next(row for row in male["evaluations"] if row["species_id"] == "glalie_mega" and row["league_id"] == "great")
        self.assertTrue(glalie["impossible"])
        self.assertIn("1571", glalie["impossible_reason"])
        self.assertFalse(mega["impossible"])
        self.assertEqual(mega["rank"], 30)
        self.assertAlmostEqual(mega["rank_percent"], 99.29, places=2)

        quag = by_index["26"]
        great = next(row for row in quag["evaluations"] if row["species_id"] == "quagsire" and row["league_id"] == "great")
        self.assertEqual(great["rank"], 316)
        self.assertAlmostEqual(great["rank_percent"], 92.31, places=2)

        self.assertIn(by_index["31"]["decision"], {"keep", "transfer", "edge"})
        self.assertIn(by_index["32"]["decision"], {"keep", "transfer", "edge"})
        self.assertTrue(any(row.get("practical") for row in by_index["31"]["evaluations"] if row))
        self.assertEqual(by_index["91"]["decision"], "keep")
        self.assertEqual(by_index["92"]["decision"], "keep")
        self.assertEqual(by_index["93"]["decision"], "edge")

        mega_clefable = next(row for row in by_index["38"]["evaluations"]
                             if row["species_id"] == "clefable_mega" and row["league_id"] == "great")
        self.assertFalse(mega_clefable["impossible"])
        self.assertEqual(mega_clefable["level"], 14.5)
        self.assertEqual(mega_clefable["cp"], 1488)

        for block in report["search_blocks"]:
            self.assertNotIn("!alola", block["query"])
            self.assertNotIn("!galar", block["query"])
            self.assertIn("expected_count", block)
            if block["kind"] == "transfer":
                caught = search_matches(report["copies"], block["query"])
                self.assertFalse(any(copy["decision"] == "keep" for copy in caught))
                self.assertEqual(block["expected_count"], len(caught))
                if any(copy["decision"] != "transfer" for copy in caught):
                    self.assertTrue(block["extras"])

    def test_shadow_purified_and_lucky_rules(self):
        rows = [
            scan_row(1, "Snorunt", 361, "♂", (1, 9, 13), 20, status=1),
            scan_row(2, "Quagsire", 195, "♀", (6, 14, 13), 28, status=2),
            scan_row(3, "Eevee", 133, "♂", (2, 7, 10), 1, lucky=1),
        ]
        report = review_csv(csv_from(rows), catalog=self.catalog)
        shadow, purified, lucky = report["copies"]
        self.assertEqual(shadow["status"], "shadow")
        self.assertEqual(purified["status"], "purified")
        self.assertEqual(shadow["pool"], "shadow")
        self.assertEqual(purified["pool"], "regular")
        self.assertIsNotNone(shadow["purify_preview"])
        self.assertEqual(shadow["purify_preview"]["ivs"], [3, 11, 15])
        self.assertGreaterEqual(shadow["purify_preview"]["level"], 25)
        mega = next(row for row in shadow["evaluations"] if row.get("mega"))
        self.assertTrue(mega["impossible"])
        self.assertNotIn("Always keep a lucky", lucky["reason"])
        self.assertNotEqual(lucky.get("always_keep"), True)
        if lucky["decision"] == "transfer":
            self.assertIn("3", report["lucky_without_use"])

    def test_practical_compare_uses_matchups_not_stat_product_cutoffs(self):
        rows = [
            scan_row(1, "Quagsire", 195, "♀", (6, 14, 13), 28),
            scan_row(2, "Quagsire", 195, "♂", (0, 15, 14), 20),
        ]
        report = review_csv(csv_from(rows), catalog=self.catalog)
        first, second = report["copies"]
        great = next(row for row in first["evaluations"] if row["species_id"] == "quagsire" and row["league_id"] == "great")
        self.assertIn("practical", great)
        self.assertGreaterEqual(great["practical"]["matchup_wins"] + great["practical"]["matchup_losses"], 1)
        self.assertIn("practical_delta", great)
        self.assertNotIn("99.5", report["rules"])
        self.assertEqual(report["rules"]["meta_top_n"], 18)
        self.assertEqual(report["rules"]["shield_scenarios"], [0, 1, 2])
        for copy in (first, second):
            self.assertNotRegex(copy["reason"], r"\b[SABC] rank\b")
            if copy["decision"] == "keep":
                self.assertIn("Keep for", copy["reason"])

    def test_dashboard_saves_and_reuses_the_review(self):
        csv_text = csv_from([scan_row(1, "Eevee", 133, "♂", (2, 7, 10), 1)])
        with TemporaryDirectory() as tmp:
            first = build_dashboard(tmp, csv_text=csv_text, save=True, catalog=self.catalog)
            second = build_dashboard(tmp, catalog=self.catalog)
            self.assertEqual(first["status"], "ready")
            self.assertFalse(first["cached"])
            self.assertTrue(second["cached"])
            self.assertEqual(first["counts"], second["counts"])
            self.assertNotIn("csv", first)
            missing = request_dashboard(tmp + "-empty", None, catalog=self.catalog)
            self.assertEqual(missing["status"], "missing_scans")
            with self.assertRaises(ValueError):
                request_dashboard(tmp, {"csv": csv_text, "extra": True}, catalog=self.catalog)


if __name__ == "__main__":
    unittest.main()

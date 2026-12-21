"""Check consecutive review-log pages and their observed-role exports."""
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from countercurrent.battle_log import SpeciesNames
from countercurrent.catalog import Catalog
from countercurrent.review_log import parse_review_log
from countercurrent.review_log_trends import page_trends


ROOT = Path(__file__).resolve().parents[1]


class ReviewLogTrendTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.names = SpeciesNames(Catalog.pinned())

    def pages(self, source):
        _, entries = parse_review_log(source)
        return page_trends(entries, self.names)

    def test_page_boundaries_include_all_outcomes_and_final_partial_page(self):
        headers = "Team (lead first): Altaria, Azumarill, Skarmory\n"
        outcomes = "W: Umbreon\nL: Drapion\nT: Umbreon\n"
        pages = self.pages(headers + outcomes * 66 + "W: Drapion\nSet 51\nL: Drapion\nT: ?\n")
        self.assertEqual([(p["first_battle"], p["last_battle"]) for p in pages],
                         [(1, 100), (101, 200), (201, 201)])
        self.assertEqual([(p["wins"], p["losses"], p["ties"]) for p in pages],
                         [(34, 33, 33), (33, 34, 33), (0, 0, 1)])
        self.assertEqual(pages[0]["own_leads"][0]["win_rate"], .34)
        self.assertEqual(pages[2]["unknown_opponent_leads"], 1)
        self.assertEqual(len(self.pages(headers + "W\n" * 100)), 1)
        self.assertEqual(self.pages(headers), [])

    def test_swap_is_per_battle_and_roles_never_come_from_team_order(self):
        page, = self.pages(
            "Team: Altaria, Azumarill, Skarmory\nSwap: Azumarill\nW: Umbreon\nL: Drapion\n"
            "Lead: Altaria\nSwap: Azumarill\nT: Drapion\n"
            "Swap: Jellicent\nL: Umbreon\n"
            "Swap: Altaria\nL: ?\n"
            "Swap: Skarmory\nTeam change: Skarmory -> Dunsparce\nL: Gourgeist\n"
            "Swap: Dunsparce\n=== Great League ===\nW: Drapion\n"
            "Lead: Azumarill\nSwap: Skarmory\nT: Umbreon\n")
        self.assertEqual([(r["species"], r["battles"], r["win_rate"]) for r in page["own_swaps"]],
                         [("azumarill", 2, .5), ("skarmory", 1, 0)])
        self.assertEqual(page["unknown_own_swaps"], 5)
        self.assertEqual(page["unknown_own_leads"], 4)
        self.assertEqual([r["species"] for r in page["opponent_leads"]], ["drapion", "umbreon"])
        self.assertEqual(page["unknown_opponent_leads"], 2)

    def test_cli_writes_markdown_csv_and_json_without_replacing_files(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            log, markdown, csv_path = (path / name for name in ("log.txt", "page.md", "page.csv"))
            log.write_text("Team (lead first): Altaria, Azumarill, Skarmory\n"
                           "Swap: Azumarill\nW: Umbreon\nL: ?\nT: Umbreon\n", encoding="utf-8")
            args = [sys.executable, "-m", "countercurrent", "review-log", str(log)]
            text = subprocess.check_output(args, cwd=ROOT, text=True, timeout=20)
            report = json.loads(subprocess.check_output([
                *args, "--json", "--markdown-out", str(markdown), "--csv-out", str(csv_path),
            ], cwd=ROOT, timeout=20))
            self.assertIn("100-battle page trends", text)
            page, = report["pages"]
            self.assertEqual(page["battles"], 3)
            self.assertEqual(report["loss_status"], {"skipped": 1})
            self.assertIn("### Page 1 · battles 1–3", markdown.read_text())
            with csv_path.open(newline="", encoding="utf-8") as stream:
                records = list(csv.DictReader(stream))
            self.assertEqual([r["group"] for r in records],
                             ["overall", "own_leads", "own_swaps", "opponent_leads"])
            self.assertEqual(float(records[0]["win_rate"]), 1 / 3)
            self.assertEqual((records[2]["species"], records[2]["unknown_roles"]), ("azumarill", "2"))
            self.assertEqual(records[3]["ties"], "1")
            original = markdown.read_bytes()
            failure = subprocess.run([*args, "--markdown-out", str(markdown)], cwd=ROOT,
                                     capture_output=True, text=True, timeout=20)
            self.assertNotEqual(failure.returncode, 0)
            self.assertIn("Output already exists", failure.stderr)
            self.assertEqual(markdown.read_bytes(), original)

    def test_page_filter_scopes_text_json_trends_and_exports(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            log = path / "log.txt"
            log.write_text(
                "=== Great League ===\nTeam (lead first): Altaria, Azumarill, Skarmory\n"
                + "W: Jolteon\n" * 98 + "L: Umbreon\nL: Umbreon\n"
                + "Swap: Azumarill\nW: Drapion\nL: Drapion\n",
                encoding="utf-8",
            )
            args = [sys.executable, "-m", "countercurrent", "review-log", str(log)]
            full = json.loads(subprocess.check_output([*args, "--json"], cwd=ROOT, timeout=20))
            markdown, csv_path = path / "page.md", path / "page.csv"
            scoped = json.loads(subprocess.check_output([
                *args, "--page", "2", "--json", "--markdown-out", str(markdown),
                "--csv-out", str(csv_path),
            ], cwd=ROOT, timeout=20))
            text = subprocess.check_output([*args, "--page", "2"], cwd=ROOT, text=True, timeout=20)

            self.assertEqual(full["battles"], 102)
            self.assertEqual([p["page"] for p in full["pages"]], [1, 2])
            self.assertEqual((scoped["battles"], scoped["wins"], scoped["losses"]), (2, 1, 1))
            self.assertEqual(scoped["pages"], full["pages"][1:])
            self.assertEqual(scoped["reviews"], full["reviews"][-1:])
            self.assertEqual(scoped["loss_status"], {"skipped": 1})
            self.assertEqual([row["label"] for row in full["weak_archetypes"]], ["umbreon"])
            self.assertEqual(scoped["weak_archetypes"], [])
            self.assertIn("Page 2 · battles 101–102", text)
            self.assertIn("Line 105", text)
            self.assertNotIn("Umbreon", text)
            self.assertNotIn("Page 1", text)
            self.assertIn("### Page 2 · battles 101–102", markdown.read_text())
            self.assertNotIn("Page 1", markdown.read_text())
            with csv_path.open(newline="", encoding="utf-8") as stream:
                records = list(csv.DictReader(stream))
            self.assertEqual({(row["page"], row["first_battle"], row["last_battle"])
                              for row in records}, {("2", "101", "102")})
            self.assertIn("drapion", {row["species"] for row in records})

    def test_invalid_page_fails_without_creating_export(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            log, target = path / "log.txt", path / "page.md"
            log.write_text("W: Umbreon\n", encoding="utf-8")
            args = [sys.executable, "-m", "countercurrent", "review-log", str(log)]
            for page in ("0", "-1", "2", "1.5"):
                with self.subTest(page=page):
                    result = subprocess.run([*args, "--page", page, "--markdown-out", str(target)],
                                            cwd=ROOT, capture_output=True, text=True, timeout=20)
                    self.assertEqual(result.returncode, 2)
                    self.assertIn("--page", result.stderr)
                    self.assertFalse(result.stdout)
                    self.assertFalse(target.exists())

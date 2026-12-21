"""Tests for contextual GBL parsing, loss evidence and offline CLI rendering."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from countercurrent.catalog import Catalog
from countercurrent.review_log import Matchups, OWN_POLICIES, assessment, parse_review_log, review

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = """Season 29 — Daydream Destinations
=== Great League (Dec 1–8) ===
Team (lead first): Altaria, Azumarill, Skarmory
Rank 18 · Set 1
L: Caterpie, Weedle, Wurmple # synthetic practice
Ace 2003 (Set 2)
L - Caterpie, Wurmple, Weedle
W: Melmetal, Talonflame, Azumarill
Team change: Skarmory -> Clodsire
L: Caterpie, Wurmple, Weedle
T: Altaria, ?, Skarmory
"""


class ReviewLogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.matchups = Matchups(Catalog.pinned(season="daydream-destinations"))

    def test_context_headers_team_changes_notes_and_standalone_results(self):
        season, rows = parse_review_log(
            "\ufeff# Season 29: Daydream Destinations\n=== Great League (Jan 1–8) ===\n"
            "Team: Altaria / Azumarill / Skarmory\nRank 19 3–2\n"
            "* W: Jolteon, Umbreon, Vaporeon — shielded early\n"
            "Lead: Azumarill\nAltaria, ?, Wigglytuff L (lag)\n-2011\n"
            "Ace 2011\nT\nTeam change: Skarmory → Clodsire\n"
            "L: ?\n=== Master League: Mega Edition (Feb 5–9) ===\n"
            "Team change — Palkia (Origin), Dialga (Origin), Ho-Oh\n"
            "Lead: Ho-Oh\nW. Mega Gyarados / Mewtwo / Kyogre\n")
        self.assertEqual(season, "Season 29: Daydream Destinations")
        self.assertEqual([row.battle.result for row in rows], list("WLTLW"))
        self.assertEqual([row.set_number for row in rows], [1, 1, 2, 2, 1])
        self.assertEqual([row.set_header for row in rows], ["Rank 19 3–2"] * 2 + ["Ace 2011"] * 2 + [None])
        self.assertEqual([row.battle.lead for row in rows], [None, "Azumarill", "Azumarill", None, "Ho-Oh"])
        self.assertEqual(rows[0].line, 5)
        self.assertEqual(rows[0].dates, "Jan 1–8")
        self.assertIn("shielded early", rows[0].battle.note)
        self.assertEqual(rows[1].battle.note, "(lag)")
        self.assertEqual(rows[1].battle.opponents, ("Altaria", None, "Wigglytuff"))
        self.assertEqual(rows[3].battle.team, ("Altaria", "Azumarill", "Clodsire"))
        self.assertEqual(rows[4].league, "Master League: Mega Edition")

    def test_league_boundary_clears_team_and_rejects_bad_team_directive(self):
        _, rows = parse_review_log(
            "Team (lead first): Altaria, Azumarill, Skarmory\n- L\n=== Ultra League ===\n- L",
            initial_league="GL")
        self.assertEqual((rows[0].league, rows[0].battle.lead), ("GL", "Altaria"))
        self.assertEqual((rows[1].league, rows[1].battle.team, rows[1].battle.lead),
                         ("Ultra League", None, None))
        with self.assertRaisesRegex(ValueError, "Line 2"):
            parse_review_log("Season 29\nTeam change: Altaria -> Skarmory")
        with self.assertRaisesRegex(ValueError, "Line 2"):
            parse_review_log("Ace\nL: Azumarill, Altaria, Skarmory, Gengar")

    def test_unsupported_incomplete_or_contradictory_losses_are_not_simulated(self):
        season, rows = parse_review_log(
            "Season 29\n=== Great League ===\nL: Altaria, Skarmory, Jellicent\n"
            "Team: Poliwrath, Mandibuzz, Skarmory\nL: Altaria, Skarmory, ?\n"
            "Lead: Jellicent\nL: Altaria, Skarmory, Jellicent\n"
            "=== Unknown Cup ===\nTeam: Poliwrath, Mandibuzz, Skarmory\n"
            "L: Altaria, Skarmory, Jellicent\n")
        report = review(season, rows, self.matchups)
        self.assertEqual(report["loss_status"], {"skipped": 4})
        self.assertEqual([row["reason"] for row in report["reviews"]], [
            "Missing or unresolved own team", "Incomplete or unresolved opponent team",
            "Explicit lead does not resolve to a teammate", "Unknown league or unsupported cup rules",
        ])

    def test_assessment_separates_repeatable_wins_from_fragile_or_unknown_results(self):
        def simulate(cells, lead=True):
            return dict(lead_recorded=lead, scenarios=[dict(order=("azumarill",), cells=[
                dict(policy=OWN_POLICIES[0], utility=utility, first_swap=None) for utility in cells])])
        self.assertEqual(assessment(simulate([1, 1, 1, 1]))[0], "hidden_winnable")
        self.assertEqual(assessment(simulate([1, 1, 1, 1], lead=False))[0], "lead_to_test")
        self.assertEqual(assessment(simulate([1, 1, 1, None]))[0], "conditional_win")
        self.assertEqual(assessment(simulate([0, .5, 0, 0]))[0], "no_win_found")
        self.assertEqual(assessment(simulate([None] * 4))[0], "unresolved")

    def test_weaknesses_pool_actual_results_by_team_and_format_only(self):
        season, rows = parse_review_log(
            "=== Great League ===\nTeam: Poliwrath, Mandibuzz, Skarmory\n"
            "L: Azumarill, Umbreon, Drapion\nL: Azumarill, Mandibuzz, Umbreon\n"
            "T: Azumarill, Drapion, Umbreon\nTeam change: Mandibuzz, Skarmory, Poliwrath\n"
            "W: Azumarill, ?, ?\nL: Azumarill, ?, ?\n"
            "=== Ultra League ===\nTeam: Poliwrath, Mandibuzz, Skarmory\n"
            "W: Azumarill, Drapion, Umbreon\n")
        with patch.object(self.matchups, "simulate", side_effect=ValueError("Test skips battle engine")):
            report = review(season, rows, self.matchups)
        patterns = {(x["kind"], x["label"]): x for x in report["weak_archetypes"]}
        self.assertEqual(set(patterns), {("opponent_lead", "azumarill"), ("shared_backline_type", "dark")})
        lead = patterns["opponent_lead", "azumarill"]
        self.assertEqual((lead["format"], lead["wins"], lead["losses"], lead["ties"]), ("great", 1, 3, 1))
        self.assertEqual(patterns["shared_backline_type", "dark"]["losses"], 2)

    def test_bundled_formats_and_exact_build_validation(self):
        self.assertEqual(self.matchups.format("Great League (Mega Edition)"), ("great-mega", None))
        self.assertEqual(self.matchups.format("2027 GO EUIC Cup"), ("great-mega", "championship"))
        self.assertEqual(self.matchups.format("Jungle Cup: Great League Edition"), ("great", "jungle"))
        with self.assertRaisesRegex(ValueError, "outside championship eligibility"):
            self.matchups.build("great-mega", "championship", "sableye_mega", False)
        with self.assertRaisesRegex(ValueError, "released|Mega"):
            self.matchups.build("great", None, "sableye_mega", False)

    def test_real_engine_and_cli_json_text(self):
        with TemporaryDirectory() as directory:
            log = Path(directory) / "sample.txt"
            log.write_text(SAMPLE, encoding="utf-8")
            builds = Path(directory) / "builds.json"
            builds.write_text(json.dumps([dict(species_id="altaria", fast_move="DRAGON_BREATH",
                                                charged_moves=["SKY_ATTACK", "MOONBLAST"],
                                                ivs=[4, 12, 15], level=25.5)]))
            args = [sys.executable, "-m", "countercurrent", "review-log", str(log), "--builds", str(builds)]
            report = json.loads(subprocess.check_output([*args, "--json"], cwd=ROOT, timeout=30))
            text = subprocess.check_output(args, cwd=ROOT, text=True, timeout=30)
        self.assertEqual(report["catalog"], "daydream-destinations")
        self.assertEqual((report["battles"], report["wins"], report["losses"], report["ties"]), (5, 1, 3, 1))
        self.assertFalse(report["eligible_for_strategic_ranking"])
        self.assertEqual(report["loss_status"], {"hidden_winnable": 2, "lead_to_test": 1})
        self.assertIn("hidden winnable", text)
        self.assertIn("Practice altaria lead", text)
        self.assertIn("Weak opponent patterns", text)
        loss = report["reviews"][0]
        self.assertEqual(loss["note"], "synthetic practice")
        self.assertEqual(loss["simulation"]["own_builds"][0]["kit_source"], "supplied build")
        self.assertEqual(loss["simulation"]["own_builds"][0]["modeled_ivs"], [4, 12, 15])
        cells = loss["simulation"]["scenarios"][0]["cells"]
        self.assertEqual(len(cells), 8)
        self.assertTrue(all(cell["turns"] > 0 and cell["reason"] == "faint" for cell in cells))
        self.assertEqual(len(report["reviews"][-1]["simulation"]["scenarios"]), 3)

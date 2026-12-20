"""Regression coverage for saved reports and Pokémon GO search syntax."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from countercurrent.catalog import Catalog
from countercurrent.search_strings import (
    BOX_EXAMPLES, family_dex_numbers, main, report_targets, resolve_targets, search_queries,
)


class SearchStringsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def dex(self, *targets):
        return family_dex_numbers(self.catalog, resolve_targets(self.catalog, targets))

    def invoke(self, *args):
        stdout = StringIO()
        with redirect_stdout(stdout):
            main(args)
        return stdout.getvalue().splitlines()

    def rejects(self, message, *args):
        stderr = StringIO()
        with redirect_stderr(stderr), self.assertRaises(SystemExit) as failure:
            self.invoke(*args)
        self.assertEqual(failure.exception.code, 2)
        self.assertIn(message, stderr.getvalue())

    def test_first_middle_and_final_stage_all_find_the_same_family(self):
        for member in ("pawniard", "bisharp", "kingambit"):
            with self.subTest(member=member):
                self.assertEqual(self.dex(member), (624, 625, 983))

    def test_branching_regional_baby_and_variant_families(self):
        for target, numbers in (
            ("hydrapple", (840, 841, 842, 1011, 1019)),
            ("obstagoon", (263, 264, 862)),
            ("Mr. Rime", (122, 439, 866)),
            ("raichu_alolan", (25, 26, 172)),
            ("venusaur_mega", (1, 2, 3)),
            ("venusaur_purified", (1, 2, 3)),
            ("sableye_mega", (302,)),
        ):
            with self.subTest(target=target):
                self.assertEqual(self.dex(target), numbers)

    def test_bidirectional_links_work_without_family_ids(self):
        catalog = SimpleNamespace(species={
            "first": {"dex": 1, "family": {"evolutions": ["middle", "unknown"]}},
            "middle": {"dex": 2},
            "last": {"dex": 3, "family": {"parent": "middle"}},
            "last_form": {"dex": 3},
            "unrelated": {"dex": 4},
        })
        self.assertEqual(family_dex_numbers(catalog, ("last_form",)), (1, 2, 3))

    def test_normalization_numeric_aliases_and_duplicate_targets(self):
        self.assertEqual(self.dex(" ObStAgOoN ", "263", "264", "sableye"), (263, 264, 302, 862))
        with self.assertRaisesRegex(ValueError, "Unknown species"):
            self.dex("not_in_catalog")

    def test_saved_report_shapes_and_top(self):
        first = ["kingambit", "sableye", "obstagoon"]
        second = ["annihilape", "sableye", "dudunsparce"]
        builds = [{"species_id": name} for name in first]
        for report in (
            {"baseline": [{"team": builds}, {"team": second}], "box": [{"species_id": "eevee"}]},
            {"results": [{"team": builds}, {"team": second}], "request": {"team": second}},
            {"best_teams": [{"order": builds}, {"order": second}], "surprise_teams": []},
            {"final_ranking": [{"config": "|".join(f"{sid}:0" for sid in first)},
                               {"config": "|".join(f"{sid}:1" for sid in second)}]},
        ):
            with self.subTest(section=next(iter(report))):
                self.assertEqual(report_targets(report, top=1), tuple(first))
                self.assertEqual(report_targets(report), (*first, "annihilape", "dudunsparce"))

    def test_invalid_ranked_report_fails_closed(self):
        for report in (
            [], {"box": []}, {"results": []}, {"baseline": [{"team": [{}] * 3}]},
            {"final_ranking": [{"config": "a:0|b:0|c:0|malformed"}]},
        ):
            with self.subTest(report=report), self.assertRaises(ValueError):
                report_targets(report)

    def test_modes_filters_and_mega_cap(self):
        examples = (
            ("keepers", "great", None, False, "624,625,983&cp-1500"),
            ("keepers", "ultra", None, True, "624,625,983&cp-2500&0-1attack&3-4defense&3-4hp"),
            ("keepers", "great-mega", None, False, "624,625,983"),
            ("keepers", "master", None, True, "624,625,983&4*"),
            ("hunt", "great", None, False, "624,625,983"),
            ("catches", "little", 0, False, "624,625,983&age0"),
            ("catches", "little", 3, False, "624,625,983&age0-3"),
        )
        for mode, league, days, iv_screen, expected in examples:
            with self.subTest(mode=mode, league=league, days=days):
                self.assertEqual(search_queries((983, 624, 625), mode=mode, league=league,
                                                days=days, iv_screen=iv_screen), (expected,))

    def test_chunks_repeat_filters_and_keep_every_dex(self):
        queries = search_queries((9, 8, 7, 1000, 8), mode="catches", days=0, max_length=11)
        self.assertEqual(queries, ("7,8,9&age0", "1000&age0"))
        self.assertTrue(all(len(query) <= 11 for query in queries))
        with self.assertRaisesRegex(ValueError, "too small"):
            search_queries((1000,), mode="catches", days=0, max_length=8)

    def test_real_saved_report_and_bundled_league_agree(self):
        report = BOX_EXAMPLES / "meta" / "great.json"
        first = report_targets(json.loads(report.read_text()), top=1)
        expected = ",".join(map(str, self.dex(*first))) + "&cp-1500"
        self.assertEqual(self.invoke("--report", str(report), "--top", "1"), [expected])
        self.assertEqual(self.invoke("--league", "great", "--top", "1"), [expected])

    def test_holiday_report_and_cup_flag(self):
        report = BOX_EXAMPLES / "meta" / "holiday.json"
        result = self.invoke("--report", str(report), "--cup", "holiday", "--top", "1",
                             "--mode", "catches", "--days", "0")
        self.assertEqual(len(result), 1)
        self.assertTrue(result[0].endswith("&age0"))
        self.assertNotIn("cp", result[0])
        self.rejects("disagrees with the saved report", "--report", str(report), "--cup", "2026-go-laic")

    def test_cup_filters_targets_before_expanding_their_families(self):
        # Holiday allows Abomasnow's Grass/Ice typing and excludes Kingambit.
        self.assertEqual(self.invoke("--cup", "holiday", "--species", "kingambit", "abomasnow",
                                     "--mode", "hunt"), ["459,460"])
        # Holiday admits Pidgeot. Selecting it includes both preceding stages.
        self.assertEqual(self.invoke("--cup", "holiday", "--species", "pidgeot", "--mode", "hunt"),
                         ["16,17,18"])
        self.rejects("No species match", "--cup", "holiday", "--species", "kingambit")

    def test_embedded_custom_cup_cap_applies_to_keepers(self):
        with TemporaryDirectory() as work:
            report = Path(work) / "cup.json"
            report.write_text(json.dumps({
                "cup": {"cup_id": "custom", "league": "great", "cp_cap": 1200},
                "best_teams": [{"order": ["kingambit", "obstagoon", "sableye"]}],
            }))
            self.assertEqual(self.invoke("--report", str(report)),
                             ["263,264,302,624,625,862,983&cp-1200"])

    def test_invalid_cli_combinations_produce_clear_errors(self):
        for message, args in (
            ("Supply --report", ()),
            ("Unknown species", ("--species", "missing")),
            ("Unknown cup", ("--cup", "missing")),
            ("formats disagree", ("--cup", "holiday", "--league", "master")),
            ("requires --mode catches", ("--species", "eevee", "--days", "2")),
            ("requires a league", ("--species", "eevee", "--iv-screen")),
            ("requires a saved or bundled report", ("--species", "eevee", "--top", "3")),
        ):
            with self.subTest(args=args):
                self.rejects(message, *args)


if __name__ == "__main__":
    unittest.main()

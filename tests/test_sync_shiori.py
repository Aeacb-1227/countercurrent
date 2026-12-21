from pathlib import Path
import unittest

from countercurrent.sync_shiori import parties


PAGE = (Path(__file__).parent / "fixtures/sync/pokeshiori.html").read_text(encoding="utf-8")


class ShioriTests(unittest.TestCase):
    def test_keeps_published_order_and_counts(self):
        self.assertEqual(parties(PAGE, season=28, league="great"), [
            (["azumarill", "skarmory", "quagsire"], 12),
            (["quagsire", "skarmory", "azumarill"], 4),
        ])
        grouped = PAGE.replace("12 uses", "1,012 uses")
        self.assertEqual(parties(grouped, season=28, league="great")[0][1], 1012)

    def test_rejects_wrong_or_ambiguous_selection(self):
        for old, new in (
            ('value="28"', 'value="29"'),
            ('value="great"', 'value="great_mega"'),
            ('value="all"', 'value="term1"'),
            ('value="29"', 'value="29" selected'),
            ('selected value="great"', 'value="great"'),
        ):
            with self.subTest(old=old), self.assertRaises(ValueError):
                parties(PAGE.replace(old, new), season=28, league="great")

    def test_rejects_whole_page_on_partial_or_changed_table(self):
        for old, new in (
            ("</table>", ""), ("<th>Team</th>", "<th>Species</th>"),
            ("<td>2</td>", "<td>3</td>"), ("</td>", ""),
            ("?season=28", "?season=27"), ("/en/pokemon/", "/private/"),
            ('<a href="/en/pokemon/skarmory?season=28">Skarmory</a>', ""),
            ("4 uses", "0 uses"), ("4 uses", "4.5 uses"), ("4 uses", "1,23 uses"),
            ("4 uses", "14 uses"),
            ("4 uses", "private data"), ("</table>", "</table><table></table>"),
        ):
            with self.subTest(old=old, new=new), self.assertRaises(ValueError) as exc:
                parties(PAGE.replace(old, new), season=28, league="great")
            self.assertNotIn("private", str(exc.exception))

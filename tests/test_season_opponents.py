import csv
from pathlib import Path
import unittest

from scripts import season_opponents as intake

FIX = Path(__file__).parent / "fixtures/season"


class SeasonTests(unittest.TestCase):
    def test_boundary_unknown_partial_future(self):
        with (FIX / "log.csv").open() as stream:
            rows = list(csv.DictReader(stream))
        src = dict(kind="battle", season=29)
        cutoff = intake.instant("2026-12-04")
        def read(row):
            return intake.observation(row, src, cutoff, str.lower)
        self.assertEqual(read(rows[0])["start"], intake.START.isoformat())
        self.assertIsNone(read(rows[4])["species_ids"][1])
        for index in (2, 3, 5):
            with self.assertRaises(ValueError):
                read(rows[index])
        with self.assertRaises(ValueError):
            read(dict(rows[1], season="28"))

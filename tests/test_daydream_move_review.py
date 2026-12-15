from unittest import TestCase

from countercurrent.catalog import Catalog
from countercurrent.season_overlay import DAYDREAM_DESTINATIONS


class DaydreamMoveReview(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned(season=DAYDREAM_DESTINATIONS)

    def test_psystrike_only_cost_changes(self):
        historical = Catalog.pinned().moves["PSYSTRIKE"]
        self.assertEqual((historical["power"], historical["energy"]), (90, 45))
        self.assertEqual(self.catalog.moves["PSYSTRIKE"], {**historical, "energy": 50})

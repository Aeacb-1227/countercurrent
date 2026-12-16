import json
from pathlib import Path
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

    def test_complete_mega_inventory_and_slot_isolation(self):
        path = Path(__file__).resolve().parents[1] / "data/pvpoke/daydream-mega-review-2026-12-15.json"
        review = json.loads(path.read_text())
        expected = review["extraChargedMoves"]
        moves = {key: move for key, move in self.catalog.moves.items() if move.get("isMegaMove")}
        self.assertEqual(set(moves), {row[0] for row in expected.values()})
        actual = {}
        for form in self.catalog.species:
            base = form.removesuffix("_purified")
            if base != form and base in expected:
                expected[form] = expected[base]
        for form, species in self.catalog.species.items():
            for slot in ("fastMoves", "chargedMoves"):
                self.assertTrue(moves.keys().isdisjoint(species[slot]), (form, slot))
            extras = species.get("extraChargedMoves", [])
            if "mega" in species.get("tags", []) and extras:
                self.assertEqual(len(extras), 1, form)
                actual[form] = [moves[extras[0]][field] for field in review["columns"]]
            else:
                self.assertTrue(moves.keys().isdisjoint(extras), form)
        self.assertEqual(actual, expected)

    def test_kingambit_retains_community_day_attack(self):
        move = self.catalog.moves["KOWTOW_CLEAVE"]
        self.assertEqual((move["type"], move["power"], move["energy"]), ("dark", 75, 40))
        for form in ("pawniard", "bisharp", "kingambit"):
            species = self.catalog.species[form]
            for slot in ("chargedMoves", "eliteMoves"):
                self.assertEqual(species.get(slot, []).count("KOWTOW_CLEAVE"),
                                 int(form == "kingambit"), (form, slot))

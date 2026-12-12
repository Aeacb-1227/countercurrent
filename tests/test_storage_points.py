from datetime import date
import unittest

from countercurrent.catalog import Catalog, battle_stats
from countercurrent.pokegenie_storage import Projections
from countercurrent.storage_matchups import Matchups
from countercurrent.storage_points import PointCheck, lagging, rank_grade, stat_letter


class StoragePointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned(season="daydream-destinations")
        cls.projections = Projections(cls.catalog)

    def test_stat_and_practical_letters_are_independent(self):
        self.assertEqual(stat_letter(99.5), "S")
        self.assertEqual(stat_letter(97.99), "B")
        self.assertEqual(rank_grade(0, 1000), "S")
        self.assertEqual(rank_grade(1, 1000), "A")
        self.assertEqual(rank_grade(5, 100), "B")
        self.assertEqual(rank_grade(11, 100), "C")
        self.assertEqual(rank_grade(30, 100), "D")
        self.assertEqual(rank_grade(0, 0), "—")

    def test_charge_damage_bulk_and_cmp_use_real_stats(self):
        matchups = Matchups(self.projections, [], date(2026, 12, 12))
        check = PointCheck(matchups)
        league = "Great League"
        own = self.projections.best("corviknight", (1, 10, 14), league, 50, 1)
        rival = self.catalog.species["melmetal"]
        foe = battle_stats(rival, (1, 9, 13), 15, self.projections.cpms)
        foe_kit = "THUNDER_SHOCK", ("ROCK_SLIDE", "DOUBLE_IRON_BASH")
        check.opponents = lambda _: (("fixture", foe, foe_kit),)
        values, raw, valid = check.static(own, league)
        self.assertTrue(valid)
        self.assertIn((0, "bulk", "ROCK_SLIDE"), raw)
        self.assertIn((0, "bulk", "THUNDER_SHOCK"), raw)
        self.assertTrue(any(direction == "attack" and move in
                            self.catalog.species["corviknight"]["chargedMoves"]
                            for _, direction, move in raw))
        self.assertEqual(values[0, "CMP", ""], (own.attack > foe.attack) - (own.attack < foe.attack))
        self.assertEqual(lagging(values, values), ())

    def test_practical_reference_can_differ_from_stat_product_leader(self):
        matchups = Matchups(self.projections, [], date(2026, 12, 12))
        check = PointCheck(matchups)
        league = "Great League"
        bulky = self.projections.reference("corviknight", league, 50)
        attack = self.projections.best("corviknight", (8, 5, 6), league, 50, 1)
        self.assertGreater(bulky.stat_product, attack.stat_product)
        check.spreads = lambda *args, **kwargs: (("product", bulky), ("attack", attack))
        check.opponents = lambda _: (("fixture", bulky, ("SAND_ATTACK", ("SKY_ATTACK",))),)
        charge, cmp = (0, "attack", "SKY_ATTACK"), (0, "CMP", "")
        vectors = {bulky: {charge: -4, cmp: -1}, attack: {charge: -3, cmp: 1}}
        check.static = lambda stats, _: (vectors[stats], {}, True)
        self.assertEqual(check.field_reference("corviknight", league, 50), attack)

    def test_transfer_requires_every_league_and_uses_favorable_direction(self):
        great, ultra = ("form", "Great League", 50), ("form", "Ultra League", 50)
        attack, bulk = (0, "attack", "CHARGE"), (0, "bulk", "FAST")
        def result(hits, endured, damage, incoming):
            return None, {attack: -hits, bulk: endured}, {attack: damage, bulk: incoming}
        from types import SimpleNamespace
        builds = {(index, scope): SimpleNamespace(level=40) for scope in (great, ultra)
                  for index in ("a", "b")}
        results = {"a": {great: result(3, 5, 40, 8), ultra: result(3, 5, 40, 8)},
                   "b": {great: result(2, 6, 50, 7), ultra: result(3, 5, 40, 8)}}
        self.assertTrue(PointCheck.covers("a", "b", results["a"], builds, results))
        results["b"][ultra] = result(3, 4, 40, 9)
        self.assertFalse(PointCheck.covers("a", "b", results["a"], builds, results))
        del results["b"][ultra]
        self.assertFalse(PointCheck.covers("a", "b", results["a"], builds, results))

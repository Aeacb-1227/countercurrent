import unittest

from research_engine.battle_state_core import Move

from countercurrent.exhaustive_search import (
    Loadout, choose_panel, collapse_purified, distinct_by_dex,
)
from countercurrent.shield_duel import make_fighter


def _loadout(species, fast, charged, *, purified=False, ivs=(1, 15, 15), level=20.0):
    move_fast = Move(fast, "normal", 5, energy_gain=10, turns=2)
    move_charged = tuple(Move(name, "normal", 40, energy_cost=35) for name in charged)
    fighter = make_fighter(species, ("normal",), 100, 100, 100, False, move_fast, move_charged)
    return Loadout(
        loadout_id=f"{species}|{fast}|{','.join(charged)}|{ivs}|{level}",
        species_id=species, dex=1, name=species, fast=fast, charged=tuple(charged),
        elite=(), legacy=(), shadow=False, purified=purified, level=level, ivs=ivs,
        cp=1500, turns_to_first_charge=8, fighter=fighter,
    )


class TeamBuilderRuleTests(unittest.TestCase):
    def test_purified_without_return_and_same_ivs_is_folded(self):
        normal = _loadout("vigoroth", "SCRATCH", ("BODY_SLAM", "BRICK_BREAK"))
        twin = _loadout("vigoroth_purified", "SCRATCH", ("BODY_SLAM", "BRICK_BREAK"), purified=True)
        with_return = _loadout("vigoroth_purified", "SCRATCH", ("BODY_SLAM", "RETURN"), purified=True)
        different_ivs = _loadout(
            "vigoroth_purified", "SCRATCH", ("BODY_SLAM", "BRICK_BREAK"),
            purified=True, ivs=(15, 15, 15),
        )
        kept, folded = collapse_purified((normal, twin, with_return, different_ivs))
        ids = {item.loadout_id for item in kept}
        self.assertEqual(folded, 1)
        self.assertIn(normal.loadout_id, ids)
        self.assertNotIn(twin.loadout_id, ids)
        self.assertIn(with_return.loadout_id, ids)
        self.assertIn(different_ivs.loadout_id, ids)

    def test_panel_keeps_a_second_charged_pair(self):
        class Catalog:
            species = {"demo": {"types": ["normal", "none"]}}
            moves = {
                "FAST": {"type": "normal", "power": 4, "energy": 0, "energyGain": 8, "turns": 2},
                "BODY": {"type": "normal", "power": 60, "energy": 35, "turns": 1},
                "ROCK": {"type": "rock", "power": 55, "energy": 45, "turns": 1},
            }
        first = _loadout("demo", "FAST", ("BODY",))
        second = _loadout("demo", "FAST", ("ROCK",))
        panel = choose_panel(Catalog(), (first, second))
        self.assertEqual({item.charged for item in panel}, {("BODY",), ("ROCK",)})

    def test_same_pokedex_trio_keeps_only_the_higher_score(self):
        rows = [
            {"score": 10, "order": [{"dex": 1, "species_id": "a"}, {"dex": 2}, {"dex": 3}]},
            {"score": 12, "order": [{"dex": 1, "species_id": "a_shadow"}, {"dex": 2}, {"dex": 3}]},
            {"score": 9, "order": [{"dex": 4}, {"dex": 5}, {"dex": 6}]},
        ]
        kept = distinct_by_dex(rows)
        self.assertEqual([row["score"] for row in kept], [12, 9])
        self.assertEqual(kept[0]["order"][0]["species_id"], "a_shadow")


if __name__ == "__main__":
    unittest.main()

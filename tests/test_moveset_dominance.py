import unittest

from research_engine.battle_state_core import Move

from countercurrent.moveset_dominance import charged_dominates, fast_dominates, prune_movesets
from countercurrent.catalog import MoveSet


def charged(name, power, energy, move_type="normal", chance=0.0, target=None, buffs=(0, 0)):
    return Move(name, move_type, power, energy_cost=energy, buff_apply_chance=chance,
                buff_target=target, buffs=buffs)


class DominanceTests(unittest.TestCase):
    def test_same_type_weaker_move_is_removed(self):
        strong = charged("STRONG", 60, 35)
        weak = charged("WEAK", 50, 35)
        self.assertTrue(charged_dominates(strong, weak))
        self.assertFalse(charged_dominates(weak, strong))

    def test_different_typing_is_kept(self):
        body = charged("BODY", 60, 35, "normal")
        rock = charged("ROCK", 55, 35, "rock")
        self.assertFalse(charged_dominates(body, rock))
        self.assertFalse(charged_dominates(rock, body))

    def test_self_debuff_is_not_treated_as_free_damage(self):
        nuke = charged("NUKE", 90, 45, chance=1.0, target="self", buffs=(-2, 0))
        clean = charged("CLEAN", 60, 35)
        self.assertFalse(charged_dominates(nuke, clean))
        self.assertFalse(charged_dominates(clean, nuke))

    def test_fractional_debuff_is_not_ordered(self):
        maybe = charged("MAYBE", 50, 35, chance=0.5, target="opponent", buffs=(-1, 0))
        plain = charged("PLAIN", 55, 35)
        self.assertFalse(charged_dominates(plain, maybe))

    def test_different_fast_durations_are_kept(self):
        short = Move("SHORT", "normal", 4, energy_gain=8, turns=2)
        long = Move("LONG", "normal", 8, energy_gain=12, turns=3)
        self.assertFalse(fast_dominates(long, short))
        self.assertFalse(fast_dominates(short, long))

    def test_prune_drops_only_the_worse_charged_move(self):
        species = "example"
        sets = (
            MoveSet(species, "FAST", ("STRONG",), (), (), (), False, True),
            MoveSet(species, "FAST", ("WEAK",), (), (), (), False, True),
            MoveSet(species, "FAST", ("STRONG", "WEAK"), (), (), (), False, True),
        )
        table = {
            "FAST": {"moveId": "FAST", "type": "normal", "power": 4, "energy": 0,
                     "energyGain": 8, "turns": 2},
            "STRONG": {"moveId": "STRONG", "type": "normal", "power": 60, "energy": 35, "turns": 1},
            "WEAK": {"moveId": "WEAK", "type": "normal", "power": 40, "energy": 35, "turns": 1},
        }
        kept, dropped = prune_movesets(sets, table)
        self.assertEqual(dropped, 2)
        self.assertEqual([item.charged_moves for item in kept], [("STRONG",)])


if __name__ == "__main__":
    unittest.main()

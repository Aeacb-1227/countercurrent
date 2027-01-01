"""Owner bait branches and energy-aware shield calls."""
import unittest

from research_engine.battle_state_core import Combatant, Move
from research_engine.selective_bait import choose_selective_charge, choose_selective_shield


FAST = Move("FAST", "normal", 8, energy_gain=4, turns=2)
CHEAP = Move("CHEAP", "normal", 35, energy_cost=35)
HEAVY = Move("HEAVY", "normal", 110, energy_cost=55)
WEAK_HEAVY = Move("WEAK_HEAVY", "normal", 40, energy_cost=55)


def mon(hp, energy, attack=120, defense=120):
    return Combatant("test", ("normal",), attack, defense, hp, hp, energy=energy)


class SelectiveBaitTests(unittest.TestCase):
    def test_bait_when_big_move_is_representable_and_feared(self):
        decision = choose_selective_charge(
            mon(120, 100), mon(80, 0), FAST, (CHEAP, HEAVY), FAST, (HEAVY,),
            opponent_shields=1, own_shields=1)
        self.assertEqual(decision.move, CHEAP)
        self.assertEqual(decision.reason, "selective_bait")

    def test_no_bait_when_about_to_be_kod(self):
        decision = choose_selective_charge(
            mon(8, 100), mon(80, 55), FAST, (CHEAP, HEAVY), FAST, (HEAVY,),
            opponent_shields=1, own_shields=1)
        self.assertEqual(decision.move, HEAVY)
        self.assertEqual(decision.reason, "about_to_faint_best_move")

    def test_heavy_move_when_opponent_has_no_shields(self):
        decision = choose_selective_charge(
            mon(120, 100), mon(80, 0), FAST, (CHEAP, HEAVY), FAST, (HEAVY,),
            opponent_shields=0, own_shields=1)
        self.assertEqual(decision.move, HEAVY)
        self.assertEqual(decision.reason, "no_shields_best_move")

    def test_no_heavy_move_into_a_likely_shield(self):
        decision = choose_selective_charge(
            mon(120, 100), mon(80, 0), FAST, (CHEAP, HEAVY), FAST, (HEAVY,),
            opponent_shields=2, own_shields=1)
        self.assertEqual(decision.move, CHEAP)
        self.assertIn(decision.reason, {"selective_bait", "avoid_heavy_into_likely_shield"})

    def test_no_bait_when_the_big_move_is_not_threatening(self):
        decision = choose_selective_charge(
            mon(120, 100), mon(200, 0, defense=200), FAST, (CHEAP, WEAK_HEAVY), FAST, (WEAK_HEAVY,),
            opponent_shields=1, own_shields=1)
        self.assertEqual(decision.move.energy_cost, WEAK_HEAVY.energy_cost)

    def test_do_not_shield_a_survivable_first_move_the_attacker_cannot_upgrade(self):
        self.assertFalse(choose_selective_shield(
            mon(160, 0), mon(120, 35), CHEAP, FAST, (CHEAP, HEAVY),
            defender_shields=1, attacker_shields=1))

    def test_shield_a_lethal_hit(self):
        self.assertTrue(choose_selective_shield(
            mon(40, 0), mon(120, 55), HEAVY, FAST, (CHEAP, HEAVY),
            defender_shields=1, attacker_shields=0))


if __name__ == "__main__":
    unittest.main()

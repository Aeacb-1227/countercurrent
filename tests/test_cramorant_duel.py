import unittest

from research_engine.battle_state_core import Move

from countercurrent.shield_duel import duel, make_fighter


def _pair(cram_hp=160):
    cram = make_fighter(
        "cramorant", ("flying", "water"), 140, 100, 160, False,
        Move("PECK", "flying", 1, energy_gain=5, turns=1),
        (Move("SURF", "water", 65, energy_cost=40), Move("DIVE", "water", 60, energy_cost=40)),
    )
    opp = make_fighter(
        "opp", ("normal",), 90, 90, 120, False,
        Move("TACKLE", "normal", 1, energy_gain=5, turns=1),
        (Move("BODY", "normal", 20, energy_cost=35),),
    )
    return cram, opp, cram_hp


class CramorantDuelTests(unittest.TestCase):
    def test_high_hp_surf_fires_the_arroku_missile_into_an_unshielded_charge(self):
        cram, opp, _hp = _pair()
        result = duel(
            cram, opp, 0, 0, policy="greedy", turn_cap=1,
            start_energy_a=40, start_energy_b=35,
        )
        self.assertIn("GULP_MISSILE_ARROKUDA", result.charged_throws_a)
        self.assertEqual(result.form_a, "base")
        self.assertEqual(result.stages_b[1], -1)
        self.assertLess(result.hp_b, opp.hp - 16)

    def test_half_hp_dive_fires_the_pikachu_missile(self):
        cram, opp, hp = _pair()
        result = duel(
            cram, opp, 0, 0, policy="greedy", turn_cap=1,
            start_hp_a=hp // 2, start_energy_a=40, start_energy_b=35,
        )
        self.assertIn("GULP_MISSILE_PIKACHU", result.charged_throws_a)
        self.assertEqual(result.stages_b[0], -2)
        self.assertEqual(result.form_a, "base")

    def test_a_shielded_charge_does_not_fire_the_missile(self):
        cram, opp, _hp = _pair()
        scary = make_fighter(
            "opp", ("normal",), 90, 90, 120, False,
            Move("TACKLE", "normal", 1, energy_gain=5, turns=1),
            (Move("BOOM", "normal", 200, energy_cost=35),),
        )
        result = duel(
            cram, scary, 1, 0, policy="greedy", turn_cap=1,
            start_energy_a=40, start_energy_b=35,
        )
        self.assertNotIn("GULP_MISSILE_ARROKUDA", result.charged_throws_a)
        self.assertEqual(result.form_a, "gulping")
        self.assertEqual(result.shields_left_a, 0)


if __name__ == "__main__":
    unittest.main()

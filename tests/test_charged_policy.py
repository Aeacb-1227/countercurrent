import unittest

from research_engine.battle_state_core import Move

from countercurrent.classification_build import charged_move_roles
from countercurrent.shield_duel import choose_charged, duel, fight_three, make_fighter


def _ice_pair():
    fast = Move("SNOW", "ice", 6, energy_gain=8, turns=2)
    spear = Move("SPEAR", "ice", 70, energy_cost=40)
    blizzard = Move("BLIZZARD", "ice", 140, energy_cost=75)
    return fast, spear, blizzard


class ChargedRoleTests(unittest.TestCase):
    def test_icicle_spear_is_the_bait_and_blizzard_is_the_nuke(self):
        _fast, spear, blizzard = _ice_pair()
        roles = charged_move_roles((spear, blizzard), ("ice",))
        self.assertEqual(roles["bait_move"], "SPEAR")
        self.assertEqual(roles["nuke_move"], "BLIZZARD")
        self.assertGreater(roles["bait_raw"], 0)

    def test_equal_power_debuff_is_named_and_is_not_a_bait_pair(self):
        twister = Move("TWISTER", "dragon", 70, energy_cost=40)
        crunch = Move(
            "CRUNCH", "dark", 70, energy_cost=45,
            buff_apply_chance=0.2, buffs_opponent=(-1, 0),
        )
        roles = charged_move_roles((twister, crunch), ("dragon",))
        self.assertEqual(roles["bait_raw"], 0)
        self.assertIn("CRUNCH", roles["debuff_moves"])
        self.assertEqual(roles["nuke_move"], "TWISTER")


class BankPolicyTests(unittest.TestCase):
    def _pair(self):
        fast, spear, blizzard = _ice_pair()
        actor = make_fighter("wall", ("ice",), 130, 120, 180, False, fast, (spear, blizzard))
        tick = Move("TICK", "normal", 1, energy_gain=3, turns=1)
        body = Move("BODY", "normal", 40, energy_cost=70)
        tank = make_fighter("tank", ("normal",), 70, 90, 280, False, tick, (body,))
        return actor, tank

    def test_bank_reaches_blizzard_and_greedy_does_not(self):
        actor, tank = self._pair()
        banked = duel(actor, tank, 0, 0, policy="bank", turn_cap=80)
        greedy = duel(actor, tank, 0, 0, policy="greedy", turn_cap=80)
        self.assertIn("BLIZZARD", banked.charged_throws_a)
        self.assertNotIn("BLIZZARD", greedy.charged_throws_a)
        self.assertIn("SPEAR", greedy.charged_throws_a)

    def test_shields_draw_the_classified_bait(self):
        actor, tank = self._pair()
        shielded = duel(actor, tank, 0, 2, policy="bank", turn_cap=30)
        self.assertIn("SPEAR", shielded.charged_throws_a)

    def test_a_fast_move_knockout_does_not_spend_a_charge(self):
        fast = Move("F", "normal", 80, energy_gain=10, turns=1)
        charge = Move("C", "normal", 90, energy_cost=35)
        actor = make_fighter("a", ("normal",), 180, 100, 120, False, fast, (charge,))
        victim = make_fighter(
            "b", ("normal",), 40, 40, 20, False,
            Move("T", "normal", 1, energy_gain=4, turns=1),
            (Move("B", "normal", 30, energy_cost=40),),
        )
        chosen = choose_charged(
            actor, 40, 0, victim, victim.hp, 0, 0,
            policy="bank", actor_hp=actor.hp, opp_energy=0,
        )
        self.assertIsNone(chosen)

    def test_a_cheaper_knockout_is_not_replaced_by_the_nuke(self):
        fast = Move("F", "normal", 1, energy_gain=20, turns=1)
        bait = Move("BAIT", "normal", 50, energy_cost=35)
        nuke = Move("NUKE", "normal", 140, energy_cost=75)
        actor = make_fighter("a", ("normal",), 160, 100, 140, False, fast, (bait, nuke))
        victim = make_fighter(
            "b", ("normal",), 40, 40, 40, False,
            Move("T", "normal", 1, energy_gain=4, turns=1),
            (Move("B", "normal", 30, energy_cost=60),),
        )
        chosen = choose_charged(
            actor, 80, 0, victim, 30, 0, 0,
            policy="bank", actor_hp=actor.hp, opp_energy=0,
        )
        self.assertEqual(chosen.move_id, "BAIT")

    def test_a_losing_cmp_does_not_keep_farming(self):
        fast, spear, blizzard = _ice_pair()
        actor = make_fighter("slow", ("ice",), 90, 110, 160, False, fast, (spear, blizzard))
        threat = Move("THREAT", "normal", 200, energy_cost=40)
        opponent = make_fighter(
            "fast", ("normal",), 160, 90, 200, False,
            Move("T", "normal", 1, energy_gain=8, turns=1),
            (threat,),
        )
        chosen = choose_charged(
            actor, 40, 0, opponent, opponent.hp, 0, 0,
            policy="bank", actor_hp=40, opp_energy=40,
        )
        self.assertIsNotNone(chosen)
        self.assertEqual(chosen.move_id, "SPEAR")

    def test_bank_throws_the_debuff_move_greedy_never_reaches(self):
        fast = Move("BREATH", "dragon", 4, energy_gain=4, turns=1)
        twister = Move("TWISTER", "dragon", 45, energy_cost=40)
        crunch = Move(
            "CRUNCH", "dark", 70, energy_cost=45,
            buff_apply_chance=0.2, buffs_opponent=(-1, 0),
        )
        actor = make_fighter("dragon", ("dragon",), 140, 110, 160, False, fast, (twister, crunch))
        tank = make_fighter(
            "tank", ("normal",), 80, 100, 260, False,
            Move("TICK", "normal", 1, energy_gain=3, turns=1),
            (Move("BODY", "normal", 40, energy_cost=70),),
        )
        banked = duel(actor, tank, 0, 0, policy="bank", turn_cap=80)
        greedy = duel(actor, tank, 0, 0, policy="greedy", turn_cap=80)
        self.assertIn("CRUNCH", banked.charged_throws_a)
        self.assertNotIn("CRUNCH", greedy.charged_throws_a)

    def test_a_three_pokemon_battle_carries_the_shields_forward(self):
        fast = Move("F", "normal", 8, energy_gain=8, turns=1)
        charge = Move("C", "normal", 80, energy_cost=40)
        our = [
            make_fighter(f"a{i}", ("normal",), 150, 80, 40, False, fast, (charge,))
            for i in range(3)
        ]
        theirs = [
            make_fighter(f"b{i}", ("normal",), 90, 70, 30, False, fast, (charge,))
            for i in range(3)
        ]
        result = fight_three(our, theirs, 1, 0, policy="greedy", turn_cap=40)
        self.assertTrue(result["won"])
        self.assertGreater(result["rating"], 500)


if __name__ == "__main__":
    unittest.main()

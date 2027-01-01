"""PvPoke TrainingAI switch, overfarm, timing, and shield-save rules."""
import unittest

from research_engine.battle_state_core import Combatant, Move
from research_engine.selective_bait import choose_selective_charge
from research_engine.training_strategy import (
    choose_training_switch, should_delay_charge, should_overfarm, should_save_shield,
)


def mon(hp, energy=0, attack=120, defense=100, max_hp=None):
    cap = hp if max_hp is None else max_hp
    return Combatant("test", ("normal",), attack, defense, cap, hp, energy=energy)


FAST = Move("FAST", "normal", 4, energy_gain=3, turns=2)
HARD = Move("HARD", "fighting", 6, energy_gain=3, turns=2)
CHARGE = Move("NUKE", "normal", 80, energy_cost=50)
PUP = Move("POWER_UP_PUNCH", "fighting", 40, energy_cost=35)
CLOSE = Move("CLOSE_COMBAT", "fighting", 100, energy_cost=45, buff_apply_chance=1,
             buff_target="self", buffs=(-2, -2))


class TrainingStrategyTests(unittest.TestCase):
    def test_slightly_bad_lead_stays(self):
        members = (mon(120, attack=110), mon(120, attack=140), mon(120, attack=100))
        choice = choose_training_switch(
            0, members, mon(120, attack=120), (FAST, FAST, FAST), FAST,
            own_hp_fraction=0.9, opponent_switch_locked=False,
            opponent_can_switch=True, after_faint=False)
        self.assertIsNone(choice.target)

    def test_hard_counter_when_opponent_is_switch_locked(self):
        weak = mon(120, attack=80, defense=80)
        hard = mon(120, attack=160, defense=120)
        soft = mon(120, attack=115, defense=110)
        choice = choose_training_switch(
            0, (weak, hard, soft), mon(120, attack=130), (FAST, HARD, FAST), FAST,
            own_hp_fraction=0.8, opponent_switch_locked=True,
            opponent_can_switch=False, after_faint=False)
        self.assertEqual(choice.target, 1)
        self.assertEqual(choice.reason, "hard_counter")

    def test_preserve_switch_under_quarter_hp(self):
        choice = choose_training_switch(
            0, (mon(20, max_hp=120), mon(120), mon(120)), mon(120), (FAST, FAST, FAST), HARD,
            own_hp_fraction=0.16, opponent_switch_locked=False,
            opponent_can_switch=True, after_faint=False)
        self.assertIsNone(choice.target)
        self.assertEqual(choice.reason, "preserve_switch_advantage")

    def test_overfarm_skips_power_up_punch_and_low_hp(self):
        self.assertFalse(should_overfarm(
            mon(120, 50), mon(120, 10), FAST, (PUP,), FAST, (CHARGE,), 10))
        self.assertFalse(should_overfarm(
            mon(20, 50, max_hp=120), mon(120, 10), FAST, (CHARGE,), FAST, (CHARGE,), 10))
        self.assertTrue(should_overfarm(
            mon(120, 50), mon(120, 10), FAST, (CHARGE,), FAST, (CHARGE,), 10))

    def test_delay_charge_until_last_opponent_fast_turn(self):
        self.assertTrue(should_delay_charge(
            mon(120, 50), mon(120), FAST, (CHARGE,), Move("SLOW", "normal", 4, energy_gain=8, turns=4),
            3, (CHARGE,)))
        self.assertFalse(should_delay_charge(
            mon(120, 50), mon(10), FAST, (CHARGE,), FAST, 3, (CHARGE,)))

    def test_save_shield_on_a_doomed_switch_locked_lead(self):
        self.assertTrue(should_save_shield(
            mon(20, max_hp=120), 40, shields=1, remaining_pokemon=3,
            matchup_rating_value=300, switch_locked=True))
        self.assertFalse(should_save_shield(
            mon(20, max_hp=120), 40, shields=1, remaining_pokemon=1,
            matchup_rating_value=300, switch_locked=True))

    def test_self_debuff_is_stacked_instead_of_baited(self):
        decision = choose_selective_charge(
            mon(120, 50), mon(140), FAST, (CLOSE, CHARGE), FAST, (CHARGE,),
            opponent_shields=1, own_shields=1)
        self.assertIsNone(decision.move)
        self.assertEqual(decision.reason, "stack_self_debuff")


if __name__ == "__main__":
    unittest.main()

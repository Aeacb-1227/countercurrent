import unittest
from dataclasses import replace

from countercurrent.shield_duel import duel, make_fighter
from research_engine.battle_state_core import Combatant, Move, ordinary_damage
from research_engine.ordinary_team_battle import Member, SideState, run_battle
from research_engine.scenario_policy_battery import Policy
from research_engine.special_mechanics_state import MimikyuState


STAY = Policy("outcome_tree", "cheap", "throw_ready", "stay", False, "a")
FAST = Move("TEST_FAST", "normal", 10, energy_gain=8, turns=5)


class OwnerConfirmedR5Tests(unittest.TestCase):
    def native_pair(self, charge, *, defender_hp=500, disguise=False):
        def side(prefix, hp, energy, moves):
            return SideState(tuple(
                Member(Combatant(prefix + str(i), ("normal",), 100, 100, hp, hp,
                                 energy=energy if i == 0 else 0), FAST, moves)
                for i in range(3)
            ), shields=0, switch_clock=90)
        a = side("a", 500, charge.energy_cost, (charge,))
        b = side("b", defender_hp, 0, (Move("UNREADY", "normal", 1, energy_cost=100),))
        b = replace(b, pending_fast=3)
        if disguise:
            b = b.replace_member(replace(b.current, special_state=MimikyuState()))
        return a, b

    def assert_measured_clock(self, clock, charged, forms):
        self.assertEqual(clock.elapsed.known_ms, 0)
        self.assertEqual(clock.elapsed.charged_animations, charged)
        self.assertEqual(clock.elapsed.form_changes, forms)
        self.assertEqual(clock.remaining_ms, max(0, 45000 - charged * 10000 - forms * 3500))
        self.assertEqual(clock.ready, clock.remaining_ms == 0)

    def test_a_different_charges_advance_both_clocks_by_the_same_measured_constant(self):
        from research_engine import elapsed_clock
        # Import inside the test so every pre-fix test is collected and fails independently.
        self.assertTrue(hasattr(elapsed_clock, "CHARGED_ANIMATION_DURATION"),
                        "Missing shared measured charged-animation duration")
        self.assertEqual(elapsed_clock.CHARGED_ANIMATION_DURATION, 10.0)
        self.assertEqual(elapsed_clock.FORM_CHANGE_ANIMATION_DURATION, 3.5)
        report = elapsed_clock.animation_timing_report()
        self.assertEqual(report["duration_evidence_label"], "MEASURED")
        self.assertEqual(report["measurement_sources"], [
            "https://youtube.com/watch?v=HwKoCakHPrk",
            "https://youtube.com/watch?v=IN9bGLpgph4",
        ])
        self.assertFalse(report["official_total_published"])
        for turns, move_id in ((1, "TEST_ONE"), (2, "TEST_TWO")):
            charge = Move(move_id, "normal", 30, energy_cost=35, turns=turns)
            a, b = self.native_pair(charge)
            record = run_battle(a, b, STAY, STAY, max_turns=1)
            self.assert_measured_clock(record.a.animation_switch_clock, 1, 0)
            self.assertEqual(record.a.animation_switch_clock, record.b.animation_switch_clock)
            left = make_fighter("a", ("normal",), 100, 100, 500, False, FAST, (charge,))
            right = make_fighter("b", ("normal",), 100, 100, 500, False, FAST,
                                 (Move("UNREADY", "normal", 1, energy_cost=100),))
            result = duel(left, right, turn_cap=1, start_energy_a=35,
                          start_switch_ms_a=45000, start_switch_ms_b=45000)
            self.assert_measured_clock(result.switch_clock_a, 1, 0)
            self.assertEqual(result.switch_clock_a, result.switch_clock_b)
            self.assertTrue(result.timing["depends_on_measured_durations"])

    def test_b_form_change_adds_a_separate_measured_duration_only_when_it_occurs(self):
        charge = Move("TEST_CHARGE", "normal", 30, energy_cost=35)
        a, b = self.native_pair(charge, disguise=True)
        intact = run_battle(a, b, STAY, STAY, max_turns=1)
        self.assertTrue(intact.b.current.special_state.busted)
        self.assert_measured_clock(intact.a.animation_switch_clock, 1, 1)
        self.assertEqual(intact.a.animation_switch_clock, intact.b.animation_switch_clock)
        busted = b.replace_member(replace(b.current, special_state=MimikyuState(True, -1)))
        again = run_battle(a, busted, STAY, STAY, max_turns=1)
        self.assert_measured_clock(again.a.animation_switch_clock, 1, 0)

    def test_c_in_progress_fast_applies_after_charge_using_the_surviving_users_new_stats(self):
        charge = Move("TEST_DROP", "normal", 30, energy_cost=35,
                      buffs=(-1, 0), buff_target="opponent", buff_apply_chance=1)
        a, b = self.native_pair(charge)
        record = run_battle(a, b, STAY, STAY, max_turns=1)
        expected = ordinary_damage(replace(b.current.combatant, attack_stage=-1),
                                   a.current.combatant, FAST)
        self.assertEqual(record.a.current.combatant.hp, 500 - expected)
        self.assertEqual(record.b.current.combatant.energy, 8)
        self.assertEqual(record.b.pending_fast, 0)
        self.assertIn("b:deferred_fast:resolved_after_charge", "\n".join(record.events))
        left = make_fighter("a", ("normal",), 100, 100, 500, False, FAST, (charge,))
        right = make_fighter("b", ("normal",), 100, 100, 500, False, FAST,
                             (Move("UNREADY", "normal", 1, energy_cost=100),))
        result = duel(left, right, turn_cap=1, start_energy_a=35)
        self.assertEqual(result.hp_a, 500 - expected)
        self.assertEqual(result.energy_b, 8)
        self.assertEqual(result.deferred_fast_events[0]["outcome"], "resolved_after_charge")

    def test_d_a_fast_user_fainted_by_the_charge_has_no_fast_damage_or_energy(self):
        charge = Move("TEST_KO", "normal", 10000, energy_cost=35)
        a, b = self.native_pair(charge, defender_hp=10)
        record = run_battle(a, b, STAY, STAY, max_turns=1)
        self.assertEqual(record.a.members[0].combatant.hp, 500)
        self.assertEqual(record.b.members[0].combatant.energy, 0)
        self.assertEqual(record.b.members[0].combatant.hp, 0)
        self.assertEqual(record.b.pending_fast, 0)
        self.assertIn("b:deferred_fast:cancelled_by_charge_ko:damage=0:energy=0",
                      "\n".join(record.events))
        left = make_fighter("a", ("normal",), 100, 100, 500, False, FAST, (charge,))
        right = make_fighter("b", ("normal",), 100, 100, 10, False, FAST,
                             (Move("UNREADY", "normal", 1, energy_cost=100),))
        result = duel(left, right, turn_cap=1, start_energy_a=35)
        self.assertEqual((result.hp_a, result.hp_b, result.energy_b), (500, 0, 0))
        self.assertEqual(result.deferred_fast_events[0], {
            "side": "b", "outcome": "cancelled_by_charge_ko", "damage": 0, "energy": 0,
        })


if __name__ == "__main__":
    unittest.main()

"""Independent-clock regression suite for the 2026 experimental 3v3 engine.

Explicit ElapsedClockModel inputs are SYNTHETIC historical comparators.
The default now uses owner-provided MEASURED durations, not official totals.
"""
import unittest
from dataclasses import replace

from battle_state_core import Combatant, Move
from elapsed_clock import (ElapsedClockModel, PVP_TURN_MS,
                           SWITCH_COOLDOWN_MS, projected_switch_turns,
                           advance_switch_clock)
from ordinary_team_battle import Member, SideState, run_battle
from scenario_policy_battery import Policy
from test_shield_tree import scripted_battle


FAST = Move("TEST_FAST", "normal", 5, energy_gain=10, turns=2)
CHARGED = Move("TEST_CHARGE", "normal", 30, energy_cost=30)
LETHAL = Move("TEST_LETHAL", "normal", 10000, energy_cost=30)
STAY = Policy("outcome_tree", "cheap", "throw_ready", "stay", False, "a")
AFTER = replace(STAY, switch="after_charge_first")
QUICK = replace(STAY, switch="swap_first")


def team(prefix, *, energy=0, cooldown_turns=0, hp=500,
         attack=100, charged=(CHARGED,)):
    return SideState(tuple(
        Member(Combatant(prefix + str(i), ("normal",), attack, 100, hp, hp,
                         energy=energy if i == 0 else 0), FAST, charged)
        for i in range(3)
    ), switch_clock=cooldown_turns)


class ElapsedClockTests(unittest.TestCase):
    def test_clock_core_preserves_milliseconds_and_fails_closed(self):
        self.assertEqual(SWITCH_COOLDOWN_MS, 45_000)
        self.assertEqual(PVP_TURN_MS, 500)
        self.assertEqual(projected_switch_turns(0), 0)
        self.assertEqual(projected_switch_turns(1), 1)
        self.assertEqual(projected_switch_turns(501), 2)
        self.assertEqual(advance_switch_clock(1000, 777), 223)
        self.assertEqual(advance_switch_clock(1000, 1200), 0)
        for value in (True, -1, 1.25, "10"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                ElapsedClockModel(value)
        with self.assertRaisesRegex(ValueError, "source_id"):
            ElapsedClockModel(8000, evidence_basis="timestamped_trace_pending_review")
        with self.assertRaises(ValueError):
            ElapsedClockModel(8000, evidence_basis="certified_live")

    def test_default_measured_clock_unlocks_swap_and_rejects_implicit_sensitivity(self):
        a, b = team("a", energy=30, cooldown_turns=20), team("b")
        old = run_battle(a, b, AFTER, STAY, max_turns=1)
        self.assertEqual(old.a.active, 1)
        self.assertEqual(old.a.switch_clock, 90)
        self.assertEqual(old.elapsed_real_ms, 10000)
        self.assertIn("MEASURED", old.switch_timing_basis)
        self.assertTrue(old.timing["depends_on_measured_durations"])
        with self.assertRaisesRegex(ValueError, "explicit ElapsedClockModel"):
            run_battle(a, b, AFTER, STAY, max_turns=1, elapsed_clock_model=8500)
        with self.assertRaisesRegex(ValueError, "explicit elapsed clock model"):
            run_battle(replace(a, switch_remaining_ms=10000), b, AFTER, STAY, max_turns=1)

    def test_charge_advances_real_clock_without_multiple_pvp_turns(self):
        a, b = team("a", energy=30, cooldown_turns=20), team("b")
        model = ElapsedClockModel(10_000)
        r = run_battle(a, b, AFTER, STAY, max_turns=1, elapsed_clock_model=model)
        self.assertEqual(r.turns, 1)
        self.assertEqual(r.elapsed_real_ms, 10_500)
        self.assertEqual(r.a.active, 1)
        self.assertEqual(r.a.switch_remaining_ms, SWITCH_COOLDOWN_MS)
        self.assertEqual(r.a.switch_clock, 90)
        self.assertEqual(r.b.switch_remaining_ms, 0)
        self.assertIn("synthetic_sensitivity", r.switch_timing_basis)
        self.assertFalse(r.eligible_for_strategic_ranking)

    def test_charged_throw_too_early_cannot_unlock_post_charge_swap(self):
        a, b = team("a", energy=30, cooldown_turns=30), team("b")
        r = run_battle(a, b, AFTER, STAY, max_turns=1,
                       elapsed_clock_model=ElapsedClockModel(9000))
        self.assertEqual(r.turns, 1)
        self.assertEqual(r.a.active, 0)
        self.assertEqual(r.a.switch_remaining_ms, 5_500)
        self.assertEqual(r.a.switch_clock, 11)
        self.assertFalse(any("post_charge_swap" in e for e in r.events))

    def test_both_resolved_charges_advance_both_clocks(self):
        a = team("a", energy=30, cooldown_turns=17)
        b = team("b", energy=30, cooldown_turns=17)
        r = run_battle(a, b, AFTER, AFTER, max_turns=1,
                       elapsed_clock_model=ElapsedClockModel(4000))
        self.assertEqual(r.turns, 1)
        self.assertEqual(r.elapsed_real_ms, 8_500)
        self.assertEqual((r.a.active, r.b.active), (1, 1))
        self.assertEqual(sum("post_charge_swap" in x for x in r.events), 2)
        self.assertEqual(sum(":charge:" in x for x in r.events), 2)

    def test_cmp_second_charge_cancelled_does_not_advance_time(self):
        a = team("a", energy=30, cooldown_turns=17, charged=(LETHAL,), attack=200)
        b = team("b", energy=30, cooldown_turns=17, hp=20, attack=100)
        r = scripted_battle(a, b, AFTER, AFTER, max_turns=1,
                       elapsed_clock_model=ElapsedClockModel(4000))
        self.assertEqual(r.elapsed_real_ms, 4_500)
        self.assertEqual(sum(":charge:" in x for x in r.events), 1)
        self.assertEqual(r.a.active, 0)
        self.assertEqual(r.a.switch_remaining_ms, 4_000)

    def test_quick_swap_still_costs_one_turn(self):
        a, b = team("a"), team("b")
        r = run_battle(a, b, QUICK, STAY, max_turns=1,
                       elapsed_clock_model=ElapsedClockModel(10000))
        self.assertEqual(r.a.active, 1)
        self.assertEqual(r.turns, 1)
        self.assertEqual(r.elapsed_real_ms, 500)
        self.assertEqual(r.a.switch_remaining_ms, 44_500)
        self.assertEqual(r.a.switch_clock, 89)

    def test_exact_ms_input_and_clock_consistency(self):
        state = team("a", cooldown_turns=3)
        modeled = replace(state, switch_remaining_ms=1500)
        self.assertFalse(modeled.switch_ready)
        self.assertEqual(modeled.tick(elapsed_ms=1499).switch_remaining_ms, 1)
        self.assertTrue(modeled.tick(elapsed_ms=1500).switch_ready)
        with self.assertRaisesRegex(ValueError, "conflicts"):
            replace(state, switch_remaining_ms=1)
        with self.assertRaisesRegex(ValueError, "integer"):
            replace(state, switch_remaining_ms=1.5)
        with self.assertRaisesRegex(ValueError, "elapsed_ms"):
            modeled.tick()
        with self.assertRaisesRegex(ValueError, "elapsed_ms"):
            modeled.tick(elapsed_ms=-1)


if __name__ == "__main__":
    unittest.main()

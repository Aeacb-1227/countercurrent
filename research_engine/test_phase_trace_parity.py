import copy
import json
import unittest
from dataclasses import replace

from battle_state_core import Combatant, Move
from ordinary_team_battle import Member, SideState, run_battle
from phase_trace_parity import capture_phase, compare_phase_traces
from scenario_policy_battery import Policy


FAST = Move("FAST", "normal", 5, energy_gain=10, turns=2)
CHARGED = Move("CHARGED", "normal", 50, energy_cost=30)
STAY = Policy("outcome_tree", "cheap", "throw_ready", "stay", False, "a")


def side(prefix, *, energy=30, shields=2, fast=FAST):
    return SideState(tuple(
        Member(Combatant(prefix + str(i), ("normal",), 100., 120., 500, 500,
                         energy=energy if i == 0 else 0),
               fast, (CHARGED,))
        for i in range(3)
    ), shields=shields)


class PhaseTraceParityTests(unittest.TestCase):
    @staticmethod
    def trace(*, policy_a=STAY, policy_b=STAY, a=None, b=None, turns=1):
        result = []
        record = run_battle(
            side("a") if a is None else a,
            side("b") if b is None else b,
            policy_a, policy_b, max_turns=turns,
            phase_observer=lambda phase, x, y, t:
                result.append(capture_phase(phase, x, y, t)),
        )
        return result, record

    def test_both_zero_turn_switches_are_visible_with_complete_three_slots(self):
        switch = replace(STAY, switch="after_charge_first")
        checkpoints, result = self.trace(policy_a=switch, policy_b=switch)
        self.assertEqual(
            [c["phase"] for c in checkpoints],
            ["ready", "after_charged", "after_fast_resolution",
             "after_tick", "after_post_charge_swap"]
        )
        self.assertEqual(result.turns, 1)
        final = checkpoints[-1]
        self.assertEqual(final["turn"], 1)
        self.assertEqual(final["a"]["active"], 1)
        self.assertEqual(final["b"]["active"], 1)
        self.assertEqual(final["a"]["switch_clock"], 90)
        self.assertEqual(final["b"]["switch_clock"], 90)
        self.assertEqual(final["a"]["members"][0]["energy"], 0)
        self.assertEqual(len(final["a"]["members"]), 3)
        self.assertEqual(len(final["b"]["members"]), 3)
        self.assertEqual([m["species_id"] for m in final["b"]["members"]],
                         ["b0", "b1", "b2"])

    def test_synthetic_agreement_is_explicitly_not_game_parity(self):
        checkpoints, _ = self.trace()
        round_trip = json.loads(json.dumps(checkpoints))
        audit = compare_phase_traces(
            checkpoints, round_trip,
            source_kind="synthetic", source_reference="unit-test-ordinary-team")
        self.assertTrue(audit["matched_all_provided_checkpoints"])
        self.assertEqual(audit["discrepancies"], [])
        self.assertFalse(audit["independently_certified_2026_game_parity"])
        self.assertFalse(audit["eligible_for_strategic_ranking"])
        claimed_human = compare_phase_traces(
            checkpoints, round_trip, source_kind="human_gbl_recording",
            source_reference="claim-only-no-reviewed-footage")
        self.assertFalse(claimed_human["independently_certified_2026_game_parity"])

    def test_exact_hp_energy_cmp_and_switch_mismatches_have_paths(self):
        expected, _ = self.trace()
        for field, value in (
                ("hp", 1), ("energy", 1), ("attack_stage", 1)):
            actual = copy.deepcopy(expected)
            actual[-1]["a"]["members"][0][field] += value
            report = compare_phase_traces(
                expected, actual, source_kind="external_simulator",
                source_reference="external-synthetic-comparison")
            self.assertFalse(report["matched_all_provided_checkpoints"])
            self.assertIn(field, report["discrepancies"][0]["path"])
        actual = copy.deepcopy(expected)
        actual[-1]["b"]["active"] = 1
        report = compare_phase_traces(
            expected, actual, source_kind="synthetic",
            source_reference="mismatched-switch")
        self.assertIn(".active", report["discrepancies"][0]["path"])

    def test_missing_checkpoint_and_wrong_turn_are_reported(self):
        expected, _ = self.trace()
        actual = copy.deepcopy(expected[:-1])
        report = compare_phase_traces(
            expected, actual, source_kind="synthetic",
            source_reference="missing-phase")
        self.assertFalse(report["matched_all_provided_checkpoints"])
        self.assertIn("missing_checkpoint", report["discrepancies"][0]["path"])
        actual = copy.deepcopy(expected)
        actual[-1]["turn"] += 1
        report = compare_phase_traces(
            expected, actual, source_kind="synthetic",
            source_reference="wrong-turn")
        self.assertIn(".turn", report["discrepancies"][0]["path"])

    def test_observer_never_changes_battle_outcome(self):
        plain = run_battle(side("a"), side("b"), STAY, STAY,
                           max_turns=7)
        captured, observed = self.trace(turns=7)
        self.assertEqual(plain, observed)
        self.assertGreater(len(captured), 7)

    def test_trace_comparator_accepts_connected_mega_extra_attack_slots(self):
        extra=Move('MEGA_PLUS','normal',80,energy_cost=50,is_mega_move=True)
        second=Move('SECOND','normal',60,energy_cost=40)
        a=side('mega')
        a=a.replace_member(replace(a.current,charged=(CHARGED,second,extra),
                                   mega_third_enabled=True,mega_move_multiplier=1.0))
        points,_=self.trace(a=a)
        report=compare_phase_traces(points,json.loads(json.dumps(points)),
                                   source_kind='synthetic',source_reference='connected-mega-third-slot')
        self.assertTrue(report['matched_all_provided_checkpoints'])
        self.assertFalse(report['eligible_for_strategic_ranking'])

    def test_fast_move_pending_clock_persists_across_charge_window(self):
        four_turn = Move("LONG_FAST", "normal", 5, energy_gain=8, turns=4)
        a = side("a")
        b = side("b", energy=0, fast=four_turn)
        records, _ = self.trace(a=a, b=b, turns=1)
        charged = next(x for x in records if x["phase"] == "after_charged")
        self.assertEqual(charged["b"]["pending_fast"], 4)
        self.assertEqual(charged["b"]["members"][0]["energy"], 0)
        resolved = next(x for x in records if x["phase"] == "after_fast_resolution")
        self.assertEqual(resolved["b"]["members"][0]["energy"], 8)
        after_tick = next(x for x in records if x["phase"] == "after_tick")
        self.assertEqual(after_tick["b"]["pending_fast"], 0)
        self.assertEqual(after_tick["b"]["members"][0]["energy"], 8)

    def test_invalid_or_partial_fixture_fails_closed(self):
        expected, _ = self.trace()
        with self.assertRaisesRegex(ValueError, "provenance"):
            compare_phase_traces(expected, expected, source_kind="unknown",
                                 source_reference="x")
        with self.assertRaisesRegex(ValueError, "empty"):
            compare_phase_traces([], [], source_kind="synthetic",
                                 source_reference="x")
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            compare_phase_traces([{"phase": "ready", "turn": 0,
                                   "a": {}, "b": {}}], expected,
                                 source_kind="synthetic", source_reference="x")
        wrong = copy.deepcopy(expected)
        wrong[0]["a"]["shields"] = True
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            compare_phase_traces(expected, wrong, source_kind="synthetic",
                                 source_reference="x")
        wrong = copy.deepcopy(expected)
        wrong[-1]["turn"] = -1
        with self.assertRaisesRegex(ValueError, "out-of-order"):
            compare_phase_traces(expected, wrong, source_kind="synthetic",
                                 source_reference="x")
        wrong = copy.deepcopy(expected)
        wrong[0]["a"]["members"].pop()
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            compare_phase_traces(expected, wrong, source_kind="synthetic",
                                 source_reference="x")


if __name__ == "__main__":
    unittest.main()

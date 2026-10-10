import copy
import unittest

from battle_state_core import Combatant, Move
from ordinary_team_battle import Member, SideState
from recorded_action_replay import TurnAction, TurnFrame, run_recorded_actions
from phase_trace_parity import capture_phase
from observational_parity import (
    compare_video_observations, mechanics_coverage_ledger,
)


FAST = Move("TEST_FAST", "normal", 5, energy_gain=10, turns=2)
CHARGE = Move("TEST_CHARGE", "normal", 50, energy_cost=30)


def side(letter, *, energy=0):
    return SideState(tuple(
        Member(Combatant(letter + str(i), ("normal",), 120, 125,
                         250, 250, energy=energy if i == 0 else 0),
               FAST, (CHARGE,)) for i in range(3)), shields=0)


def synthetic_fixture(trace):
    checkpoints = {p["phase"]: (i, p) for i, p in enumerate(trace)}
    def row(phase, trainer, kind, value):
        index, x = checkpoints[phase]
        return {
            "checkpoint_index": index, "turn": x["turn"],
            "phase": phase, "frame_time_ms": index * 500,
            "side": trainer, "kind": kind, "value": value,
            "basis": "synthetic_fixture",
        }
    return {
        "schema_version": 1, "case_id": "synthetic-recorded-action-bridge",
        "mechanic_case": "post_charge_zero_turn_swap",
        "observed_date": "2026-10-10",
        "format_id": "great-mega",
        "source": {
            "kind": "synthetic", "reference": "test-only-scripted-trajectory",
            "media_sha256": "0" * 64,
            "permission_scope": "synthetic_test",
            "reviewer_ids": [], "review_status": "synthetic_test_only",
        },
        "observations": [
            row("ready", "a", "active_species", "a0"),
            row("after_charged", "a", "revealed_charged_move", "TEST_CHARGE"),
            row("after_post_charge_swap", "a", "active_species", "a2"),
        ],
    }


class RecordedActionVideoBridgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.trace = []
        cls.action_uses = {}
        cls.report = run_recorded_actions(
            side("a", energy=30), side("b"),
            (TurnFrame(
                0,
                TurnAction("charge", move_id="TEST_CHARGE", post_charge_target=2),
                TurnAction("fast")),
            ),
            phase_observer=lambda phase, a, b, turn:
                cls.trace.append(capture_phase(phase, a, b, turn)),
            action_observer=lambda index, side, kind, move_id:
                cls.action_uses.__setitem__((index, side, kind), move_id),
        )

    def test_scripted_full_team_trace_feeds_existing_video_comparator(self):
        report = compare_video_observations(
            synthetic_fixture(self.trace), self.trace,
            action_uses=self.action_uses)
        self.assertTrue(report["all_provided_observations_match"])
        self.assertEqual(report["observations_checked"], 3)
        self.assertEqual(self.report.a.active, 2)
        self.assertTrue(any(key[2] == "revealed_charged_move"
                            for key in self.action_uses))
        self.assertTrue(any(key[2] == "revealed_fast_move"
                            for key in self.action_uses))
        self.assertFalse(report["whole_three_vs_three_state_compared"])
        self.assertFalse(report["independently_certified_real_game_parity"])
        self.assertFalse(report["eligible_for_strategic_ranking"])


    def test_equipped_but_not_cast_cannot_pass_scripted_parity(self):
        missing = compare_video_observations(
            synthetic_fixture(self.trace), self.trace)
        self.assertFalse(missing["all_provided_observations_match"])
        self.assertEqual(missing["discrepancies"][0]["reason"],
                         "executed_move_not_proven_at_checkpoint")
        falsified = dict(self.action_uses)
        cast_key = next(k for k in falsified
                        if k[2] == "revealed_charged_move")
        falsified[cast_key] = "NEVER_ACTUALLY_USED"
        failed = compare_video_observations(
            synthetic_fixture(self.trace), self.trace, action_uses=falsified)
        self.assertFalse(failed["all_provided_observations_match"])

    def test_deliberately_wrong_swap_target_triggers_parity_mismatch(self):
        evidence = synthetic_fixture(self.trace)
        evidence["observations"][-1]["value"] = "a1"
        report = compare_video_observations(
            evidence, self.trace, action_uses=self.action_uses)
        self.assertFalse(report["all_provided_observations_match"])
        self.assertEqual(report["discrepancies"][0]["kind"], "active_species")
        self.assertEqual(report["discrepancies"][0]["reason"],
                         "observed_dimension_mismatch")

    def test_synthetic_bridge_never_qualifies_mechanics_as_real_verified(self):
        report = compare_video_observations(
            synthetic_fixture(self.trace), self.trace,
            action_uses=self.action_uses)
        ledger = mechanics_coverage_ledger([report])
        self.assertFalse(ledger["complete_independently_reviewed_2026_parity"])
        self.assertFalse(ledger["optimizer_ranking_allowed"])


if __name__ == "__main__":
    unittest.main()

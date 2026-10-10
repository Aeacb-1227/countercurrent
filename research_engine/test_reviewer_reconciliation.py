"""Synthetic regressions for reviewer agreement; NO real game footage here."""
import copy
from hashlib import sha256
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from battle_state_core import Combatant, Move
from ordinary_team_battle import Member, SideState
from recorded_action_replay import TurnAction, TurnFrame, run_recorded_actions
from phase_trace_parity import capture_phase
from reviewer_reconciliation import reconcile_video_reviews, main


FAST = Move("FAST", "normal", 4, energy_gain=10, turns=2)
CHARGE = Move("CHARGE", "normal", 50, energy_cost=30)


def side(prefix: str, *, energy: int = 0) -> SideState:
    return SideState(tuple(
        Member(Combatant(prefix + str(i), ("normal",), 110., 110.,
                         300, 300, energy=energy if i == 0 else 0),
               FAST, (CHARGE,)) for i in range(3)), shields=0)


def replay():
    states, moves = [], {}
    run_recorded_actions(
        side("a", energy=30), side("b"),
        (TurnFrame(0, TurnAction("charge", move_id="CHARGE"),
                   TurnAction("fast")),),
        phase_observer=lambda phase, a, b, t:
            states.append(capture_phase(phase, a, b, t)),
        action_observer=lambda i, trainer, kind, move:
            moves.__setitem__((i, trainer, kind), move),
    )
    return states, moves


def row(index, phase, trainer, kind, value, basis="direct_frame"):
    return {
        "checkpoint_index": index, "turn": 0 if index <= 3 else 1,
        "phase": phase, "frame_time_ms": index * 200,
        "side": trainer, "kind": kind, "value": value, "basis": basis,
    }


def fixture():
    # Clearly fake human-labeled test data: the product cannot authenticate
    # identities, consent or the origin of any source just from JSON strings.
    return {
        "schema_version": 1, "case_id": "TEST-only-claimed-human-recording",
        "mechanic_case": "charge_vs_fast_ko",
        "observed_date": "2026-10-10", "format_id": "great-mega",
        "source": {
            "kind": "human_gbl_recording",
            "reference": "NOT-A-REAL-RECORDING",
            "media_sha256": "a" * 64,
            "permission_scope": "private_owner_consent",
            "reviewer_ids": ["mock-reviewer-a", "mock-reviewer-b"],
            "review_status": "annotated_claim_unverified",
        },
        "observations": [
            row(0, "ready", "a", "active_species", "a0"),
            row(0, "ready", "b", "public_shields", 0),
            row(2, "after_charged", "a", "revealed_charged_move", "CHARGE"),
            row(3, "after_fast_resolution", "b", "revealed_fast_move", "FAST"),
            row(4, "after_tick", "b", "active_hp_range",
                {"min": 0, "max": 300}, "video_bar_estimate"),
            row(4, "after_tick", "b", "energy_range",
                {"min": 0, "max": 100}, "reviewed_fast_action_count"),
        ],
    }


def review(left, right, **kwargs):
    return reconcile_video_reviews(
        left, right,
        reviewer_a="mock-reviewer-a", reviewer_b="mock-reviewer-b", **kwargs)


class PairedReviewerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.states, cls.actual_actions = replay()

    def test_two_claimed_matching_reviews_no_automatic_authentication(self):
        first, second = fixture(), fixture()
        result = review(first, second, trace=self.states,
                        action_uses=self.actual_actions)
        self.assertEqual(result["review_counts"]["exact"], 6)
        self.assertEqual(result["paired_observations"], 6)
        self.assertFalse(result["review_disagreements_or_missing_annotations"])
        self.assertTrue(result["both_claimed_reviews_consistent_with_experimental_trace_only"])
        self.assertFalse(result["reviewer_independence_authenticated"])
        self.assertFalse(result["video_consent_authenticated"])
        self.assertFalse(result["consensus_annotation_manifest_automatically_generated"])
        self.assertFalse(result["independently_certified_real_game_parity"])
        self.assertFalse(result["eligible_for_strategic_ranking"])
        self.assertEqual(result["review_a_annotations_digest_not_signature"],
                         result["review_b_annotations_digest_not_signature"])

    def test_direct_conflict_does_not_pass_even_when_one_review_matches_trace(self):
        one, other = fixture(), fixture()
        other["observations"][0]["value"] = "a1"
        result = review(one, other, trace=self.states,
                        action_uses=self.actual_actions)
        self.assertEqual(result["review_counts"]["conflicts"], 1)
        self.assertEqual(result["unresolved_findings"][0]["classification"],
                         "visible_value_conflict")
        self.assertTrue(result["review_disagreements_or_missing_annotations"])
        self.assertFalse(result["both_claimed_reviews_consistent_with_experimental_trace_only"])
        self.assertEqual(
            result["experimental_trace_comparison_if_supplied"]["review_b"]["observations_failed"], 1)

    def test_overlapping_ranges_are_differences_not_automatically_intersected(self):
        one, other = fixture(), fixture()
        one["observations"][4]["value"] = {"min": 0, "max": 200}
        other["observations"][4]["value"] = {"min": 150, "max": 300}
        out = review(one, other)
        self.assertEqual(out["review_counts"]["compatible_ranges"], 1)
        self.assertTrue(out["review_disagreements_or_missing_annotations"])
        self.assertEqual(out["unresolved_findings"][0]["classification"],
                         "compatible_range_overlap_not_identical")
        self.assertFalse(out["consensus_annotation_manifest_automatically_generated"])
        other["observations"][4]["value"] = {"min": 201, "max": 300}
        out = review(one, other)
        self.assertEqual(out["review_counts"]["conflicts"], 1)
        self.assertEqual(out["unresolved_findings"][0]["classification"],
                         "range_disjoint_conflict")

    def test_compatible_frame_drift_and_over_tolerance_are_distinct(self):
        one, other = fixture(), fixture()
        other["observations"][2]["frame_time_ms"] += 100
        out = review(one, other)
        self.assertEqual(out["review_counts"]["time_tolerated"], 1)
        self.assertFalse(out["review_disagreements_or_missing_annotations"])
        self.assertEqual(out["unresolved_findings"][0]["classification"],
                         "same_value_within_frame_tolerance")
        out = review(one, other, frame_tolerance_ms=50)
        self.assertEqual(out["review_counts"]["conflicts"], 1)
        self.assertEqual(out["unresolved_findings"][0]["classification"],
                         "frame_alignment_conflict")

    def test_single_sided_and_differently_aligned_facts_are_not_discarded(self):
        one, other = fixture(), fixture()
        other["observations"].pop()
        out = review(one, other)
        self.assertEqual(out["review_counts"]["unpaired_a"], 1)
        self.assertTrue(out["review_disagreements_or_missing_annotations"])
        self.assertEqual(out["paired_observations"], 5)
        other = fixture()
        other["observations"][-1]["checkpoint_index"] = 5
        other["observations"][-1]["phase"] = "after_post_charge_swap"
        out = review(one, other)
        self.assertEqual(out["review_counts"]["unpaired_a"], 1)
        self.assertEqual(out["review_counts"]["unpaired_b"], 1)

    def test_basis_disagreement_is_not_interpreted_as_equivalent_evidence(self):
        one, other = fixture(), fixture()
        other["observations"][5]["basis"] = "video_bar_estimate"
        # Human opponent energy may not be directly read from a bar.
        with self.assertRaisesRegex(ValueError, "hidden"):
            review(one, other)
        other["observations"][5]["basis"] = "reviewed_fast_action_count"
        other["observations"][4]["basis"] = "reviewed_fast_action_count"
        with self.assertRaisesRegex(ValueError, "bar estimate"):
            review(one, other)

    def test_strict_source_and_reviewer_identity_gate(self):
        one, other = fixture(), fixture()
        for field, value in (
            ("case_id", "another-battle"),
            ("format_id", "ultra"),
            ("observed_date", "2026-10-09"),
            ("mechanic_case", "cmp"),
        ):
            mutation = copy.deepcopy(other)
            mutation[field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "scope"):
                review(one, mutation)
        for field, value in (
            ("media_sha256", "b" * 64),
            ("reference", "another-video"),
            ("permission_scope", "licensed_public"),
        ):
            mutation = copy.deepcopy(other)
            mutation["source"][field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "source"):
                review(one, mutation)
        other["source"]["reviewer_ids"] = ["mock-reviewer-a", "someone-else"]
        with self.assertRaisesRegex(ValueError, "declarations differ"):
            review(one, other)
        for a, b in (("same", "same"), ("mock-reviewer-a", "mock-reviewer-a"),
                     ("unknown", "mock-reviewer-b")):
            with self.subTest(a=a, b=b), self.assertRaisesRegex(ValueError, "distinct"):
                reconcile_video_reviews(one, fixture(), reviewer_a=a, reviewer_b=b)

    def test_synthetic_and_wrong_types_cannot_gain_human_reviewer_status(self):
        one, other = fixture(), fixture()
        for x in (one, other):
            x["source"] = {
                "kind": "synthetic", "reference": "synthetic-fixture",
                "media_sha256": "a" * 64, "permission_scope": "synthetic_test",
                "reviewer_ids": [], "review_status": "synthetic_test_only",
            }
            for row_ in x["observations"]:
                row_["basis"] = "synthetic_fixture"
        with self.assertRaisesRegex(ValueError, "human-labeled"):
            review(one, other)
        one, other = fixture(), fixture()
        for value in (True, 2001, -1, 1.2, "50"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                review(one, other, frame_tolerance_ms=value)
        for value in (True, 0, 2501, 1.5):
            with self.subTest(value=value), self.assertRaises(ValueError):
                review(one, other, max_findings=value)
        with self.assertRaisesRegex(ValueError, "without a comparison"):
            review(one, other, action_uses=self.actual_actions)

    def test_trace_event_absence_must_fail_both_even_if_move_is_equipped(self):
        one, other = fixture(), fixture()
        without = review(one, other, trace=self.states)
        self.assertFalse(without["both_claimed_reviews_consistent_with_experimental_trace_only"])
        for who in ("review_a", "review_b"):
            report = without["experimental_trace_comparison_if_supplied"][who]
            self.assertEqual(report["observations_failed"], 2)
            self.assertEqual(report["discrepancies"][0]["reason"],
                             "executed_move_not_proven_at_checkpoint")
        with_actions = review(one, other, trace=self.states,
                              action_uses=self.actual_actions)
        self.assertTrue(with_actions["both_claimed_reviews_consistent_with_experimental_trace_only"])

    def test_discrepancies_are_capped_but_not_hidden_in_counts(self):
        one, other = fixture(), fixture()
        other["observations"][0]["value"] = "a1"
        other["observations"][1]["value"] = 1
        other["observations"].pop()
        result = review(one, other, max_findings=1)
        self.assertEqual(result["review_counts"]["conflicts"], 2)
        self.assertEqual(result["review_counts"]["unpaired_a"], 1)
        self.assertEqual(len(result["unresolved_findings"]), 1)
        self.assertTrue(result["truncated_findings"])

    def test_cli_uses_only_local_outside_checkout_inputs(self):
        one, other = fixture(), fixture()
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            path_a, path_b = base / "review_a.json", base / "review_b.json"
            trace_path, action_path = base / "trace.json", base / "moves.json"
            path_a.write_text(json.dumps(one), encoding="utf-8")
            path_b.write_text(json.dumps(other), encoding="utf-8")
            trace_path.write_text(json.dumps(self.states), encoding="utf-8")
            action_path.write_text(json.dumps({
                "schema_version": 1,
                "events": [{"checkpoint_index": index, "side": trainer,
                            "kind": kind, "move_id": move}
                           for (index, trainer, kind), move
                           in self.actual_actions.items()],
            }), encoding="utf-8")
            arguments = ["--review-a", str(path_a), "--review-b", str(path_b),
                         "--reviewer-a", "mock-reviewer-a",
                         "--reviewer-b", "mock-reviewer-b"]
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(main(arguments + [
                    "--trace", str(trace_path),
                    "--action-events", str(action_path)]), 0)
            report = json.loads(output.getvalue())
            self.assertTrue(report["both_claimed_reviews_consistent_with_experimental_trace_only"])
            self.assertFalse(report["independently_certified_real_game_parity"])
            with self.assertRaisesRegex(ValueError, "same reviewer file"):
                main(["--review-a", str(path_a), "--review-b", str(path_a)] + arguments[4:])
            with self.assertRaisesRegex(ValueError, "require an explicit trace"):
                main(arguments + ["--action-events", str(action_path)])
            repo_file = Path(__file__).resolve().parent.parent / "README.md"
            with self.assertRaisesRegex(ValueError, "Git checkout"):
                main(["--review-a", str(repo_file)] + arguments[2:])
            original = b"not-a-real-movie"
            footage = base / "footage.mp4"
            footage.write_bytes(original)
            one["source"]["media_sha256"] = sha256(original).hexdigest()
            other["source"]["media_sha256"] = sha256(original).hexdigest()
            path_a.write_text(json.dumps(one), encoding="utf-8")
            path_b.write_text(json.dumps(other), encoding="utf-8")
            output = io.StringIO()
            with redirect_stdout(output):
                main(arguments + ["--media-file", str(footage)])
            check = json.loads(output.getvalue())
            self.assertTrue(check["local_media_bytes_digest_checked_not_authenticated"])
            self.assertFalse(check["reviewer_independence_authenticated"])
            footage.write_bytes(b"different-recording")
            with self.assertRaisesRegex(ValueError, "SHA256 disagrees"):
                main(arguments + ["--media-file", str(footage)])


if __name__ == "__main__":
    unittest.main()

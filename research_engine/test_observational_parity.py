import copy
import json
from hashlib import sha256
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from battle_state_core import Combatant, Move
from ordinary_team_battle import Member, SideState, run_battle
from scenario_policy_battery import Policy
from phase_trace_parity import capture_phase
from observational_parity import (
    KINDS, MECHANIC_CASES, compare_video_observations,
    mechanics_coverage_ledger, validate_evidence,
    parse_action_use_manifest, _private_read, check_local_media_sha256, main,
)


# The legacy synthetic policy fixture explicitly throws on the first
# after_charged checkpoint. Passing a move-use event is necessary: a move
# merely being EQUIPPED is not proof it appeared in the battle footage.
_COMPARE_RAW = compare_video_observations


def compare_video_observations(evidence, states, **kwargs):
    kwargs.setdefault("action_uses", {
        (1, "a", "revealed_charged_move"): "CHARGE",
    })
    return _COMPARE_RAW(evidence, states, **kwargs)


FAST = Move("FAST", "normal", 5, energy_gain=10, turns=2)
CHARGE = Move("CHARGE", "normal", 50, energy_cost=30)
STAY = Policy("outcome_tree", "cheap", "throw_ready", "stay", False, "a")


def team(letter, energy=30):
    return SideState(tuple(
        Member(Combatant(letter + str(i), ("normal",), 110, 110, 300,
                         300, energy if i == 0 else 0),
               FAST, (CHARGE,))
        for i in range(3)))


def trace():
    states = []
    switch = replace(STAY, switch="after_charge_first")
    run_battle(team("a"), team("b"), switch, switch, max_turns=1,
               phase_observer=lambda phase, a, b, turn:
                   states.append(capture_phase(phase, a, b, turn)))
    assert [s["phase"] for s in states] == [
        "ready", "after_charged", "after_fast_resolution",
        "after_tick", "after_post_charge_swap",
    ]
    return states


def row(index, states, side, kind, value, basis="synthetic_fixture", ms=None):
    return {
        "checkpoint_index": index, "turn": states[index]["turn"],
        "phase": states[index]["phase"],
        "frame_time_ms": index * 500 if ms is None else ms,
        "side": side, "kind": kind, "value": value, "basis": basis,
    }


def fixture(states=None, *, human=False, mechanism="post_charge_zero_turn_swap"):
    states = states or trace()
    def basis(kind):
        if not human:
            return "synthetic_fixture"
        if kind in ("active_hp_range", "energy_range"):
            return "video_bar_estimate"
        return "direct_frame"
    entries = [
        row(0, states, "a", "active_species", "a0",
            basis("active_species")),
        row(0, states, "b", "public_shields", 2,
            basis("public_shields")),
        row(1, states, "a", "revealed_charged_move", "CHARGE",
            basis("revealed_charged_move")),
        row(3, states, "a", "active_hp_range", {"min": 0, "max": 300},
            basis("active_hp_range")),
        row(4, states, "a", "active_species", "a1",
            basis("active_species")),
        row(4, states, "b", "active_species", "b1",
            basis("active_species")),
    ]
    source = {
        "kind": "human_gbl_recording" if human else "synthetic",
        "reference": "private-video-a1" if human else "synthetic-test-fixture",
        "media_sha256": "a" * 64,
        "permission_scope": "private_owner_consent" if human else "synthetic_test",
        "reviewer_ids": ["reviewer-1", "reviewer-2"] if human else [],
        "review_status": "annotated_claim_unverified" if human else "synthetic_test_only",
    }
    return {
        "schema_version": 1, "case_id": "synthetic-illustration",
        "mechanic_case": mechanism, "observed_date": "2026-10-10",
        "format_id": "great-mega", "source": source, "observations": entries,
    }


class VideoObservationalParityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.states = trace()

    def test_synthetic_visible_dimension_match_never_certifies_game(self):
        request = fixture(self.states)
        report = compare_video_observations(request, self.states)
        self.assertEqual(report["observations_checked"], 6)
        self.assertEqual(report["observations_matched"], 6)
        self.assertTrue(report["all_provided_observations_match"])
        self.assertFalse(report["independently_certified_real_game_parity"])
        self.assertFalse(report["whole_three_vs_three_state_compared"])
        self.assertFalse(report["eligible_for_strategic_ranking"])
        self.assertEqual(report["source_kind_unverified"], "synthetic")
        self.assertEqual(report["observed_dimensions"]["active_species"]["matched"], 3)

    def test_human_labeled_equal_trace_is_still_not_independent_parity(self):
        request = fixture(self.states, human=True)
        report = compare_video_observations(request, self.states)
        self.assertTrue(report["all_provided_observations_match"])
        self.assertEqual(report["reviewer_count_declared_not_authenticated"], 2)
        self.assertEqual(report["source_kind_unverified"], "human_gbl_recording")
        self.assertEqual(report["video_rights_declared_not_authenticated"],
                         "private_owner_consent")
        self.assertFalse(report["manual_phase_alignment_confirmed_by_external_authority"])
        self.assertFalse(report["independently_certified_real_game_parity"])
        self.assertFalse(report["hidden_bench_HP_energy_IVs_inferred"])


    def test_equipped_is_not_executed_and_cast_checkpoints_are_strict(self):
        request = fixture(self.states)
        missing = _COMPARE_RAW(request, self.states)
        self.assertFalse(missing["all_provided_observations_match"])
        self.assertEqual(missing["observations_failed"], 1)
        self.assertEqual(missing["discrepancies"][0]["reason"],
                         "executed_move_not_proven_at_checkpoint")
        wrong = _COMPARE_RAW(request, self.states, action_uses={
            (1, "a", "revealed_charged_move"): "WRONG_CHARGED_ATTACK",
        })
        self.assertEqual(wrong["observations_failed"], 1)
        self.assertEqual(wrong["discrepancies"][0]["actual_engine_value_or_alignment"],
                         "WRONG_CHARGED_ATTACK")
        with self.assertRaisesRegex(ValueError, "checkpoint-bound"):
            _COMPARE_RAW(request, self.states, action_uses={
                (0, "a", "revealed_charged_move"): "CHARGE",
            })
        with self.assertRaisesRegex(ValueError, "checkpoint-bound"):
            _COMPARE_RAW(request, self.states, action_uses={
                (1, "a", "revealed_charged_move"): True,
            })

    def test_real_observation_mismatch_and_video_frame_location(self):
        request = fixture(self.states)
        request["observations"][4]["value"] = "a2"
        actual = compare_video_observations(request, self.states)
        self.assertEqual(actual["observations_matched"], 5)
        self.assertEqual(actual["observations_failed"], 1)
        failure = actual["discrepancies"][0]
        self.assertEqual(failure["kind"], "active_species")
        self.assertEqual(failure["reason"], "observed_dimension_mismatch")
        self.assertEqual(failure["expected_observation"], "a2")
        self.assertEqual(failure["actual_engine_value_or_alignment"], "a1")
        self.assertEqual(failure["frame_time_ms"], 2000)

    def test_wrong_phase_and_missing_trace_checkpoint_are_hard_mismatches(self):
        bad_phase = fixture(self.states)
        bad_phase["observations"][0]["phase"] = "after_tick"
        out = compare_video_observations(bad_phase, self.states)
        self.assertEqual(out["discrepancies"][0]["reason"], "unmatched_turn_or_phase")
        self.assertFalse(out["all_provided_observations_match"])
        missing = fixture(self.states)
        missing["observations"][-1]["checkpoint_index"] = 20
        out = compare_video_observations(missing, self.states)
        self.assertEqual(out["discrepancies"][0]["reason"], "checkpoint_not_emitted_by_engine")
        self.assertFalse(out["independently_certified_real_game_parity"])

    def test_hp_and_energy_intervals_are_checked_not_guessed_as_exact(self):
        request = fixture(self.states)
        index = 3
        hp = self.states[index]["a"]["members"][0]["hp"]
        request["observations"][3]["value"] = {"min": hp, "max": hp}
        request["observations"].insert(
            4, row(3, self.states, "a", "energy_range",
                   {"min": 0, "max": 100}))
        result = compare_video_observations(request, self.states)
        self.assertEqual(result["observations_matched"], 7)
        request["observations"][3]["value"] = {"min": hp + 1, "max": hp + 1}
        result = compare_video_observations(request, self.states)
        self.assertEqual(result["observations_failed"], 1)
        self.assertEqual(result["discrepancies"][0]["actual_engine_value_or_alignment"], hp)

    def test_opponent_energy_must_be_explicitly_inferred_from_fast_counts(self):
        request = fixture(self.states, human=True)
        request["observations"].insert(4, row(
            3, self.states, "b", "energy_range", {"min": 0, "max": 100},
            basis="video_bar_estimate"))
        with self.assertRaisesRegex(ValueError, "hidden"):
            validate_evidence(request)
        request["observations"][4]["basis"] = "reviewed_fast_action_count"
        result = compare_video_observations(request, self.states)
        self.assertTrue(result["all_provided_observations_match"])
        self.assertFalse(result["independently_certified_real_game_parity"])

    def test_never_accept_future_bench_or_unseen_exact_ivs_as_direct_facts(self):
        for invented_kind in ("bench_species", "opponent_ivs", "hidden_moves",
                              "skill_rating", "unknown_pokemon"):
            request = fixture(self.states)
            request["observations"][0]["kind"] = invented_kind
            with self.subTest(kind=invented_kind), self.assertRaises(ValueError):
                validate_evidence(request)
        request = fixture(self.states, human=True)
        request["observations"][0]["basis"] = "reviewed_fast_action_count"
        with self.assertRaisesRegex(ValueError, "direct"):
            validate_evidence(request)

    def test_provenance_schema_not_permission_authentication(self):
        mutated = []
        for field, value in (
            ("reviewer_ids", ["same", "same"]),
            ("reviewer_ids", ["solo"]),
            ("media_sha256", "sha-does-not-exist"),
            ("permission_scope", "synthetic_test"),
            ("review_status", "certified_by_model"),
        ):
            request = fixture(self.states, human=True)
            request["source"][field] = value
            mutated.append(request)
        for request in mutated:
            with self.subTest(request=request["source"]), self.assertRaises(ValueError):
                validate_evidence(request)
        bogus = fixture(self.states)
        bogus["source"]["review_status"] = "annotated_claim_unverified"
        with self.assertRaisesRegex(ValueError, "impersonate"):
            validate_evidence(bogus)

    def test_fail_closed_on_invalid_bounds_and_nonchronological_video(self):
        for field, value in (
            ("checkpoint_index", -1),
            ("turn", "3"),
            ("frame_time_ms", -3),
            ("side", "opponent_hidden"),
            ("phase", "unverified_phase"),
        ):
            request = fixture(self.states)
            request["observations"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_evidence(request)
        request = fixture(self.states)
        request["observations"][1]["frame_time_ms"] = -1
        with self.assertRaises(ValueError):
            validate_evidence(request)
        request = fixture(self.states)
        request["observations"][1]["kind"] = "active_species"
        request["observations"][1]["value"] = "b0"
        request["observations"][1]["side"] = "a"
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            validate_evidence(request)
        request = fixture(self.states)
        request["observations"][3]["value"] = {"min": 200, "max": 100}
        with self.assertRaisesRegex(ValueError, "exceeds"):
            validate_evidence(request)

    def test_report_truncation_is_honest_and_gate_stays_closed(self):
        request = fixture(self.states)
        request["observations"][0]["value"] = "a1"
        request["observations"][4]["value"] = "a0"
        out = compare_video_observations(request, self.states, max_discrepancies=1)
        self.assertEqual(out["observations_failed"], 2)
        self.assertEqual(len(out["discrepancies"]), 1)
        self.assertTrue(out["truncated_discrepancies"])
        self.assertFalse(out["eligible_for_strategic_ranking"])

    def test_comprehensive_case_ledger_never_certifies_game(self):
        report = compare_video_observations(fixture(self.states), self.states)
        report2 = compare_video_observations(fixture(self.states, human=True,
                          mechanism="cmp"), self.states)
        report2["case_id"] = "h-02"
        ledger = mechanics_coverage_ledger([report, report2])
        self.assertEqual(ledger["total_case_families_required"],
                         len(MECHANIC_CASES))
        self.assertEqual(len(MECHANIC_CASES), 15)
        coverage = {x["case"]: x["coverage"] for x in ledger["mechanic_cases"]}
        self.assertEqual(coverage["cmp"], "has_human_annotation_unverified")
        self.assertEqual(coverage["post_charge_zero_turn_swap"],
                         "synthetic_or_simulator_only")
        self.assertEqual(coverage["special_form"], "not_submitted")
        self.assertFalse(ledger["complete_independently_reviewed_2026_parity"])
        self.assertFalse(ledger["optimizer_ranking_allowed"])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            mechanics_coverage_ledger([report, report])
        fake = dict(report, independently_certified_real_game_parity=True)
        with self.assertRaisesRegex(ValueError, "self-certified"):
            mechanics_coverage_ledger([fake])
        report2 = dict(report, observations_failed=1)
        with self.assertRaisesRegex(ValueError, "Inconsistent"):
            mechanics_coverage_ledger([report2])

    def test_human_evidence_must_include_a_directly_visible_fact(self):
        payload = fixture(self.states, human=True)
        payload["observations"] = [row(
            3, self.states, "b", "energy_range",
            {"min": 0, "max": 100}, basis="reviewed_fast_action_count")]
        with self.assertRaisesRegex(ValueError, "directly visible"):
            validate_evidence(payload)

    def test_local_video_digest_can_be_checked_without_claiming_authenticity(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "example-video.mp4"
            data = b"synthetic-not-real-game-footage"
            path.write_bytes(data)
            expected = sha256(data).hexdigest()
            self.assertTrue(check_local_media_sha256(str(path), expected))
            with self.assertRaisesRegex(ValueError, "disagrees"):
                check_local_media_sha256(str(path), "a" * 64)
            example = fixture(self.states, human=True)
            example["source"]["media_sha256"] = expected
            manifest = Path(tmp) / "manifest.json"
            recording = Path(tmp) / "simulator-trace.json"
            manifest.write_text(json.dumps(example))
            recording.write_text(json.dumps(self.states))
            import io
            from contextlib import redirect_stdout
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(main([
                    "--evidence", str(manifest), "--trace", str(recording),
                    "--media-file", str(path)]), 0)
            report = json.loads(output.getvalue())
            self.assertTrue(report["local_media_bytes_digest_checked_not_authenticated"])
            self.assertFalse(report["independently_certified_real_game_parity"])
        with self.assertRaisesRegex(ValueError, "Git checkout"):
            check_local_media_sha256(
                str(Path(__file__).resolve().parent.parent / "data" / "pvpoke" / "gamemaster.json"),
                "a" * 64)

    def test_action_manifest_parser_refuses_duplicate_and_invented_events(self):
        raw = {"schema_version": 1, "events": [{
            "checkpoint_index": 1, "side": "a",
            "kind": "revealed_charged_move", "move_id": "CHARGE",
        }]}
        self.assertEqual(parse_action_use_manifest(raw),
                         {(1, "a", "revealed_charged_move"): "CHARGE"})
        bad = [
            {"schema_version": True, "events": raw["events"]},
            {"schema_version": 1, "events": "not-an-array"},
            {"schema_version": 1, "events": raw["events"] * 2},
            {"schema_version": 1, "events": [{**raw["events"][0],
                 "side": "hidden-opponent"}]},
            {"schema_version": 1, "events": [{**raw["events"][0],
                 "move_id": "unknown"}]},
            {"schema_version": 1, "events": [{**raw["events"][0],
                 "checkpoint_index": True}]},
            {"schema_version": 1, "events": [{**raw["events"][0],
                 "extra": "secret"}]},
            {"schema_version": 1, "events": [{**raw["events"][0],
                 "kind": "hidden_backline"}]},
        ]
        for sample in bad:
            with self.subTest(sample=sample), self.assertRaises(ValueError):
                parse_action_use_manifest(sample)

    def test_cli_only_reads_explicit_outside_repo_local_evidence(self):
        request = fixture(self.states)
        with tempfile.TemporaryDirectory() as tmp:
            evidence_path = Path(tmp) / "case.json"
            trace_path = Path(tmp) / "trace.json"
            evidence_path.write_text(json.dumps(request), encoding="utf-8")
            trace_path.write_text(json.dumps(self.states), encoding="utf-8")
            self.assertEqual(validate_evidence(_private_read(str(evidence_path))),
                             request)
            import io
            from contextlib import redirect_stdout
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(main([
                    "--evidence", str(evidence_path), "--trace", str(trace_path)]), 0)
            report = json.loads(output.getvalue())
            # The trace JSON alone cannot authenticate a move being cast;
            # CLI must fail closed, rather than treating equipped as used.
            self.assertFalse(report["all_provided_observations_match"])
            self.assertEqual(report["discrepancies"][0]["reason"],
                             "executed_move_not_proven_at_checkpoint")
            # The optional companion map records an actual executed attack
            # at the precise emitted phase; the video schema is unchanged.
            action_file = Path(tmp) / "actual-used-moves.json"
            action_file.write_text(json.dumps({
                "schema_version": 1,
                "events": [{
                    "checkpoint_index": 1, "side": "a",
                    "kind": "revealed_charged_move",
                    "move_id": "CHARGE",
                }],
            }), encoding="utf-8")
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(main([
                    "--evidence", str(evidence_path), "--trace", str(trace_path),
                    "--action-events", str(action_file),
                ]), 0)
            checked = json.loads(output.getvalue())
            self.assertTrue(checked["all_provided_observations_match"])
            self.assertFalse(checked["independently_certified_real_game_parity"])
            with self.assertRaisesRegex(ValueError, "Git checkout"):
                main(["--evidence", str(evidence_path),
                      "--trace", str(trace_path),
                      "--action-events", str(Path(__file__).resolve().parent.parent
                                               / "data" / "pvpoke" / "gamemaster.json")])
        source_checkout_file = Path(__file__).resolve().parent.parent / "data" / "pvpoke" / "gamemaster.json"
        with self.assertRaisesRegex(ValueError, "Git checkout"):
            _private_read(str(source_checkout_file))


if __name__ == "__main__":
    unittest.main()

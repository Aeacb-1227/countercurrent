import copy
import unittest

from battle_state_core import Combatant, Move
from ordinary_team_battle import Member, SideState, run_battle
from phase_trace_parity import capture_phase
from replay_evidence import check_fixture, validate_fixture
from scenario_policy_battery import Policy


FAST = Move("TEST_FAST", "normal", 5, energy_gain=10, turns=2)
CHARGED = Move("TEST_CHARGE", "normal", 50, energy_cost=30)
POLICY = Policy("preserve", "cheap", "throw_ready", "stay", False, "a")


def side(prefix, energy=30):
    return SideState(tuple(Member(
        Combatant(prefix + str(i), ("normal",), 100., 120., 500, 500,
                  energy=energy if i == 0 else 0),
        FAST, (CHARGED,)) for i in range(3)), shields=2)


def trace():
    output = []
    run_battle(
        side("own"), side("op"), POLICY, POLICY,
        max_turns=2,
        phase_observer=lambda phase, a, b, turns:
            output.append(capture_phase(phase, a, b, turns)))
    return output


def fixture(t=None, kind="synthetic", observations=None):
    t = trace() if t is None else t
    if observations is None:
        observations = [
            {"path": "a.shields", "basis": kind, "locator": "0:00:01",
             "expected": t[0]["a"]["shields"]},
        ]
    return {
        "schema_version": 1,
        "fixture_id": "fixture-001",
        "provenance": {
            "source_kind": kind,
            "source_ref": "local-private-manual-reviewed-fixture",
            "recorded_date": "2026-10-10",
            "reviewed_date": "2026-10-10",
            "format_id": "great-mega",
            "reviewer_alias": "fixture-author",
            "rights_basis": (
                "self_recorded" if kind == "reviewed_real_game_recording"
                else "synthetic_or_external_fixture"),
        },
        "mechanic_tags": ["shield_priority"],
        "checkpoints": [{
            "trace_index": 0, "turn": t[0]["turn"], "phase": t[0]["phase"],
            "observations": observations,
        }],
    }


class ReplayEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.state = trace()

    def test_sparse_synthetic_assertion_matches_without_parity_promotion(self):
        result = check_fixture(fixture(self.state), self.state)
        self.assertTrue(result["matched_all_provided_observations"])
        self.assertEqual(result["observation_assertions_matched"], 1)
        self.assertEqual(result["observation_assertions_compared"], 1)
        self.assertEqual(result["source_kind_user_declared_not_authenticated"],
                         "synthetic")
        self.assertFalse(result["independently_certified_2026_game_parity"])
        self.assertFalse(result["eligible_for_strategic_ranking"])
        self.assertTrue(result["unobserved_state_not_assumed_matching"])

    def test_reviewer_claim_of_real_footage_never_auto_certifies(self):
        raw = fixture(self.state, "reviewed_real_game_recording", [
            {"path": "a.shields", "basis": "visible",
             "locator": "0:00:01.230", "expected": 2},
            {"path": "a.active", "basis": "visible",
             "locator": "0:00:01.230", "expected": 0},
            {"path": "b.members[0].species_id", "basis": "visible",
             "locator": "0:00:01.230", "expected": "op0"},
            {"path": "a.members[0].energy", "basis": "derived",
             "method": "manual fast-turn count with known start energy",
             "locator": "0:00:01.230", "lower": 20, "upper": 40},
        ])
        result = check_fixture(raw, self.state)
        self.assertTrue(result["matched_all_provided_observations"])
        self.assertEqual(result["observation_assertions_matched"], 4)
        self.assertFalse(result["recording_authenticity_independently_audited"])
        self.assertFalse(result["recording_rights_independently_audited"])
        self.assertFalse(result["independently_certified_2026_game_parity"])

    def test_wrong_observable_is_reported_with_frame_locator(self):
        raw = fixture(self.state)
        raw["checkpoints"][0]["observations"][0]["expected"] = 1
        result = check_fixture(raw, self.state)
        self.assertFalse(result["matched_all_provided_observations"])
        self.assertEqual(result["discrepancies"][0]["source_locator"], "0:00:01")
        self.assertEqual(result["discrepancies"][0]["path"], "a.shields")

    def test_wrong_phase_and_missing_checkpoint_do_not_pass(self):
        raw = fixture(self.state)
        raw["checkpoints"][0]["phase"] = "after_charged"
        result = check_fixture(raw, self.state)
        self.assertFalse(result["matched_all_provided_observations"])
        self.assertIn("turn_or_phase_mismatch",
                      [x["reason"] for x in result["discrepancies"]])
        raw["checkpoints"][0]["trace_index"] = len(self.state) + 5
        result = check_fixture(raw, self.state)
        self.assertFalse(result["matched_all_provided_observations"])
        self.assertEqual(result["discrepancies"][0]["reason"],
                         "missing_model_checkpoint")

    def test_real_footage_must_not_claim_exact_hidden_state_is_visible(self):
        hidden = [
            "a.members[0].hp", "a.members[0].energy",
            "a.members[0].defense_stage", "a.switch_clock", "b.pending_fast",
        ]
        for path in hidden:
            with self.subTest(path=path), self.assertRaisesRegex(
                    ValueError, "Hidden exact numeric state"):
                validate_fixture(fixture(
                    self.state, "reviewed_real_game_recording",
                    [{"path": path, "basis": "visible",
                      "locator": "0:00:01", "expected": 20}]))

    def test_numeric_derived_observation_requires_interval_and_method(self):
        base = {"path": "a.members[0].energy", "basis": "derived",
                "locator": "0:00:01"}
        cases = [
            ({**base, "expected": 30}, "Derived state must specify"),
            ({**base, "method": "reviewed frames", "expected": 30},
             "Derived state requires uncertainty"),
            ({**base, "method": "counted", "lower": 50, "upper": 20},
             "Inverted"),
            ({**base, "method": "counted", "lower": 30,
              "upper": float("nan")}, "Nonfinite"),
        ]
        for item, reason in cases:
            with self.subTest(item=item), self.assertRaisesRegex(ValueError, reason):
                validate_fixture(fixture(self.state, "reviewed_real_game_recording", [item]))
        good = {**base, "method": "counted fast turns", "lower": 10, "upper": 20}
        result = check_fixture(
            fixture(self.state, "reviewed_real_game_recording", [good]),
            self.state)
        self.assertFalse(result["matched_all_provided_observations"])

    def test_visible_species_must_be_active_not_unseen_bench(self):
        raw = fixture(self.state, "reviewed_real_game_recording", [
            {"path": "b.members[1].species_id", "basis": "visible",
             "locator": "0:00:01", "expected": "op1"}
        ])
        report = check_fixture(raw, self.state)
        self.assertFalse(report["matched_all_provided_observations"])
        self.assertEqual(report["discrepancies"][0]["reason"],
                         "species_not_visible_in_selected_active_slot")
        self.assertEqual(report["observation_assertions_compared"], 1)
        self.assertEqual(report["observation_assertions_matched"], 0)
        # Hypothetically revealed/sourced identities can still be tracked
        # separately; they must not be attributed to this specific frame.

    def test_model_trace_digest_changes_when_hidden_state_changes(self):
        orig = check_fixture(fixture(self.state), self.state)
        amended = copy.deepcopy(self.state)
        amended[-1]["b"]["members"][2]["energy"] = 20
        variant = check_fixture(fixture(self.state), amended)
        self.assertNotEqual(orig["model_trace_sha256"],
                            variant["model_trace_sha256"])
        self.assertFalse(variant["independently_certified_2026_game_parity"])
        self.assertTrue(variant["matched_all_provided_observations"])

    def test_false_source_claims_missing_rights_and_reviewer_fail(self):
        for modify in [
            {"rights_basis": "unlicensed_scrape"},
            {"reviewer_alias": ""},
            {"recorded_date": "2026-10-11"},
            {"source_kind": "surprise"},
        ]:
            with self.subTest(modify=modify), self.assertRaises(ValueError):
                raw = fixture(self.state, "reviewed_real_game_recording")
                raw["provenance"].update(modify)
                validate_fixture(raw)
        with self.assertRaisesRegex(ValueError, "must match"):
            raw = fixture(self.state)
            raw["checkpoints"][0]["observations"][0]["basis"] = "visible"
            validate_fixture(raw)

    def test_malformed_path_duplicate_unordered_or_ambiguous_fields_fail(self):
        bad_obs = [
            {"path": "a.members[3].energy", "basis": "synthetic",
             "locator": "0:00:01", "expected": 50},
            {"path": "__class__", "basis": "synthetic",
             "locator": "0:00:01", "expected": 50},
            {"path": "a.shields", "basis": "synthetic",
             "locator": "../secrets", "expected": 2},
            {"path": "a.shields", "basis": "synthetic",
             "locator": "0:00:01", "expected": True},
            {"path": "a.shields", "basis": "synthetic",
             "locator": "0:00:01", "expected": 2, "upper": 2},
        ]
        for obs in bad_obs:
            with self.subTest(obs=obs), self.assertRaises(ValueError):
                validate_fixture(fixture(self.state, observations=[obs]))
        raw = fixture(self.state)
        raw["checkpoints"][0]["observations"].append(
            copy.deepcopy(raw["checkpoints"][0]["observations"][0]))
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            validate_fixture(raw)
        raw = fixture(self.state)
        raw["checkpoints"].append(copy.deepcopy(raw["checkpoints"][0]))
        with self.assertRaisesRegex(ValueError, "increase strictly"):
            validate_fixture(raw)

    def test_synthetic_trace_must_remain_full_state_and_valid(self):
        raw = fixture(self.state)
        bad_trace = copy.deepcopy(self.state)
        del bad_trace[0]["a"]["members"][0]["energy"]
        with self.assertRaisesRegex(ValueError, "Missing member state"):
            check_fixture(raw, bad_trace)

    def test_source_versioned_digest_is_deterministic(self):
        a = check_fixture(fixture(self.state), self.state)
        b = check_fixture(fixture(self.state), self.state)
        self.assertEqual(a["fixture_sha256"], b["fixture_sha256"])
        modified = fixture(self.state)
        modified["fixture_id"] = "different"
        self.assertNotEqual(a["fixture_sha256"],
                            check_fixture(modified, self.state)["fixture_sha256"])


if __name__ == "__main__":
    unittest.main()

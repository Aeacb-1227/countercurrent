import copy
import unittest

from replay_evidence import check_fixture
from replay_suite import audit_evidence_suite
from test_replay_evidence import trace, fixture


def suite_case(cid, source_kind="synthetic", mismatch=False, t=None):
    t = trace() if t is None else t
    raw = fixture(t, source_kind)
    if source_kind == "reviewed_real_game_recording":
        raw["checkpoints"][0]["observations"][0]["basis"] = "visible"
    if mismatch:
        raw["checkpoints"][0]["observations"][0]["expected"] = 1
    return {
        "case_id": cid,
        "fixture": raw,
        "model_trace": copy.deepcopy(t),
        "expectation": "mismatch" if mismatch else "match",
    }


class ReplaySuiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = trace()

    def test_controls_pass_without_claiming_real_game_parity(self):
        rows = [
            suite_case("expected-consistency", t=self.t),
            suite_case("intentional-failure", mismatch=True, t=self.t)
        ]
        out = audit_evidence_suite(rows)
        self.assertEqual(out["case_count"], 2)
        self.assertEqual(out["case_expected_outcomes_passed"], 2)
        self.assertEqual(out["synthetic_positive_control_count"], 1)
        self.assertEqual(out["synthetic_negative_control_count"], 1)
        self.assertTrue(out["synthetic_control_suite_passed"])
        self.assertEqual(out["author_claimed_real_recording_cases"], 0)
        self.assertEqual(
            len(out["mechanics_without_any_claimed_real_footage"]),
            len(out["per_mechanic"]))
        self.assertFalse(out["complete_2026_three_vs_three_game_parity_certified"])
        self.assertFalse(out["eligible_for_strategic_rankings"])

    def test_negative_control_must_actually_fail(self):
        expected_to_fail = suite_case("unexercised-negative", t=self.t)
        expected_to_fail["expectation"] = "mismatch"
        result = audit_evidence_suite([
            suite_case("positive", t=self.t), expected_to_fail
        ])
        self.assertFalse(result["synthetic_control_suite_passed"])
        self.assertEqual(result["case_expected_outcomes_passed"], 1)

    def test_claimed_real_footage_counts_do_not_certify(self):
        real = suite_case("real-claim-1", "reviewed_real_game_recording", t=self.t)
        real["fixture"]["provenance"]["source_ref"] = "video-001"
        real2 = copy.deepcopy(real)
        real2["case_id"] = "real-claim-2"
        real2["fixture"]["fixture_id"] = "real-claim-2"
        rows = [
            suite_case("positive", t=self.t),
            suite_case("negative", mismatch=True, t=self.t),
            real, real2,
        ]
        result = audit_evidence_suite(rows)
        self.assertEqual(result["author_claimed_real_recording_cases"], 2)
        self.assertEqual(result["distinct_author_claimed_real_recording_refs"], 1)
        self.assertEqual(result["reused_recording_reference_count"], 1)
        self.assertEqual(
            result["per_mechanic"]["shield_priority"]["claimed_real_matching_cases"], 2)
        self.assertFalse(result["independent_review_of_claimed_sources_completed"])
        self.assertFalse(result["source_rights_and_recording_authenticity_verified"])
        self.assertFalse(result["complete_2026_three_vs_three_game_parity_certified"])

    def test_real_cases_cannot_be_marked_negative_controls(self):
        r = suite_case("real", "reviewed_real_game_recording", t=self.t)
        r["expectation"] = "mismatch"
        with self.assertRaisesRegex(ValueError, "synthetic"):
            audit_evidence_suite([r])

    def test_duplicates_and_bad_schema_fail_closed(self):
        r = suite_case("same", t=self.t)
        for cases in (
            [], [r] * 2,
            [{"case_id": "a", "fixture": r["fixture"], "model_trace": r["model_trace"]}],
            [{**r, "expectation": "maybe"}],
            [{**r, "secret_extra": 42}],
        ):
            with self.subTest(cases=cases), self.assertRaises(ValueError):
                audit_evidence_suite(cases)

    def test_mismatch_is_visible_even_if_some_observed_fields_pass(self):
        row = suite_case("positive", t=self.t)
        row["fixture"]["checkpoints"][0]["observations"].append({
            "path": "b.shields", "basis": "synthetic",
            "locator": "0:00:02", "expected": 1,
        })
        result = audit_evidence_suite([row])
        self.assertEqual(result["case_expected_outcomes_passed"], 0)
        self.assertFalse(result["cases"][0]["actual_comparison_matches"])
        self.assertEqual(result["cases"][0]["observation_count"], 2)


if __name__ == "__main__":
    unittest.main()

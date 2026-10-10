"""Aggregate replay fixtures without turning authored source labels into certification.

This acceptance matrix exposes gaps (mechanics with no author-claimed footage,
uncertainty-only observations, missing negative controls, duplicate footage)
instead of misreporting one passing toy replay as proven 2026 parity.
"""
from __future__ import annotations

import argparse
import json

from replay_evidence import TAGS, check_fixture


def audit_evidence_suite(cases: list[dict]) -> dict:
    if type(cases) is not list or not 1 <= len(cases) <= 100:
        raise ValueError("Evidence suite must contain 1..100 cases")
    seen_ids = set()
    cases_report = []
    coverage = {
        tag: {"synthetic_cases": 0, "external_simulator_cases": 0,
              "claimed_real_footage_cases": 0,
              "claimed_real_matching_cases": 0,
              "visible_fields_claimed": 0, "derived_fields_claimed": 0}
        for tag in sorted(TAGS)
    }
    negative_controls = 0
    failed_negative_controls = 0
    positive_controls = 0
    failed_positive_controls = 0
    real_refs = []
    for case in cases:
        if (type(case) is not dict or
                set(case) != {"case_id", "fixture", "model_trace", "expectation"} or
                type(case["case_id"]) is not str or not case["case_id"].strip()):
            raise ValueError("Invalid evidence suite case shape")
        if case["case_id"] in seen_ids:
            raise ValueError("Duplicate case ID")
        seen_ids.add(case["case_id"])
        outcome = case["expectation"]
        if outcome not in ("match", "mismatch"):
            raise ValueError("Expected comparison must be match or mismatch")
        report = check_fixture(case["fixture"], case["model_trace"])
        kind = case["fixture"]["provenance"]["source_kind"]
        if outcome == "mismatch" and kind != "synthetic":
            raise ValueError("Intentional negative controls must be synthetic")
        actual = report["matched_all_provided_observations"]
        expected = outcome == "match"
        expectation_satisfied = actual == expected
        cases_report.append({
            "case_id": case["case_id"],
            "source_kind_unverified": kind,
            "expected_comparison": outcome,
            "actual_comparison_matches": actual,
            "expectation_satisfied": expectation_satisfied,
            "fixture_sha256": report["fixture_sha256"],
            "trace_sha256": report["model_trace_sha256"],
            "observation_count": report["observation_assertions_compared"],
            "discrepancy_count": len(report["discrepancies"]),
        })
        if kind == "synthetic":
            if expected:
                positive_controls += 1
                failed_positive_controls += not expectation_satisfied
            else:
                negative_controls += 1
                failed_negative_controls += not expectation_satisfied
        if kind == "reviewed_real_game_recording":
            real_refs.append(case["fixture"]["provenance"]["source_ref"])
        for tag in case["fixture"]["mechanic_tags"]:
            row = coverage[tag]
            if kind == "reviewed_real_game_recording":
                row["claimed_real_footage_cases"] += 1
                row["claimed_real_matching_cases"] += actual
            else:
                row[kind + "_cases"] += 1
            for point in case["fixture"]["checkpoints"]:
                for observation in point["observations"]:
                    row["visible_fields_claimed"] += observation["basis"] == "visible"
                    row["derived_fields_claimed"] += observation["basis"] == "derived"
    all_controls = (positive_controls > 0 and negative_controls > 0 and
                    failed_positive_controls == 0 and failed_negative_controls == 0)
    real_unique = len(set(real_refs))
    return {
        "status": "author_claimed_evidence_coverage_audit_not_real_game_certification",
        "cases": cases_report,
        "case_count": len(cases_report),
        "case_expected_outcomes_passed": sum(x["expectation_satisfied"] for x in cases_report),
        "synthetic_positive_control_count": positive_controls,
        "synthetic_negative_control_count": negative_controls,
        "synthetic_control_suite_passed": all_controls,
        "author_claimed_real_recording_cases": len(real_refs),
        "distinct_author_claimed_real_recording_refs": real_unique,
        "reused_recording_reference_count": len(real_refs) - real_unique,
        "per_mechanic": coverage,
        "mechanics_without_any_claimed_real_footage": [
            tag for tag in sorted(TAGS)
            if coverage[tag]["claimed_real_footage_cases"] == 0
        ],
        "independent_review_of_claimed_sources_completed": False,
        "source_rights_and_recording_authenticity_verified": False,
        "complete_2026_three_vs_three_game_parity_certified": False,
        "eligible_for_strategic_rankings": False,
        "next_step": ("Review permissioned actual footage independently, check all "
                      "mechanics categories and complete-battle timing alignment. "
                      "Set acceptance thresholds before testing held-out recordings."),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Offline suite of source-linked experimental replay comparisons")
    parser.add_argument("--manifest", required=True,
                        help="Private JSON list of {case_id,fixture,model_trace,expectation}")
    args = parser.parse_args(argv)
    from pathlib import Path
    try:
        from countercurrent.today_log import _private_path
    except ModuleNotFoundError:
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from countercurrent.today_log import _private_path
    path = _private_path(Path(args.manifest))
    with path.open(encoding="utf-8") as handle:
        obj = json.load(handle)
    print(json.dumps(audit_evidence_suite(obj), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

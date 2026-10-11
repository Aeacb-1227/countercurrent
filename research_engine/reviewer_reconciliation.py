"""Reconcile two *claimed* independent reviews of the same battle footage.

Never auto-merge observations: disagreement and unpaired facts must remain
visible to human adjudicators. Human-labelled input or matching video bytes
do not authenticate reviewer independence, consent, or Niantic game parity.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path

if __package__:
    from .observational_parity import (
        _private_file, _private_read, check_local_media_sha256,
        compare_video_observations, parse_action_use_manifest, validate_evidence,
        RANGED,
    )
else:
    from observational_parity import (
        _private_file, _private_read, check_local_media_sha256,
        compare_video_observations, parse_action_use_manifest, validate_evidence,
        RANGED,
    )


def _digest(value: dict) -> str:
    """Canonical parsed-annotation digest, NOT an identity signature."""
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                             ensure_ascii=False).encode("utf-8")).hexdigest()


def _review_id(value: str) -> str:
    if type(value) is not str or not value.strip() or len(value) > 120:
        raise ValueError("Reviewer identity must be declared nonempty text")
    return value.strip().casefold()


def _key(row: dict) -> tuple[int, int, str, str, str]:
    return (row["checkpoint_index"], row["turn"], row["phase"],
            row["side"], row["kind"])


def _key_json(key: tuple) -> dict:
    return dict(zip(("checkpoint_index", "turn", "phase", "side", "kind"), key))


def reconcile_video_reviews(
    left: dict, right: dict, *,
    reviewer_a: str, reviewer_b: str,
    frame_tolerance_ms: int = 250,
    trace: list[dict] | None = None,
    action_uses: dict | None = None,
    media_digest_locally_checked: bool = False,
    max_findings: int = 100,
) -> dict:
    """Compare two reviewer files without creating invented consensus evidence.

    A matching trace only means BOTH claimed reviewer annotations agree with
    that particular experimental replay. It is not independently validated
    full-state game parity or proof that reviewers were independent.
    """
    validate_evidence(left)
    validate_evidence(right)
    if (left["source"]["kind"] != "human_gbl_recording" or
            right["source"]["kind"] != "human_gbl_recording"):
        raise ValueError("Paired reviewer reconciliation requires human-labeled video")
    identity = ("case_id", "mechanic_case", "observed_date", "format_id")
    for field in identity:
        if left[field] != right[field]:
            raise ValueError("Reviewer files disagree about case scope: " + field)
    source_fields = ("kind", "reference", "media_sha256",
                     "permission_scope", "review_status")
    for field in source_fields:
        if left["source"][field] != right["source"][field]:
            raise ValueError("Reviewer files refer to different video source: " + field)
    source_ids_a = {_review_id(i) for i in left["source"]["reviewer_ids"]}
    source_ids_b = {_review_id(i) for i in right["source"]["reviewer_ids"]}
    if source_ids_a != source_ids_b:
        raise ValueError("Reviewer declarations differ between annotation files")
    a, b = _review_id(reviewer_a), _review_id(reviewer_b)
    if a == b or a not in source_ids_a or b not in source_ids_a:
        raise ValueError("Two distinct named declared reviewers are required")
    if (type(frame_tolerance_ms) is not int or
            not 0 <= frame_tolerance_ms <= 2000):
        raise ValueError("Frame tolerance must be 0..2000 integer milliseconds")
    if type(media_digest_locally_checked) is not bool:
        raise ValueError("Media byte digest checked flag must be boolean")
    if type(max_findings) is not int or not 1 <= max_findings <= 2500:
        raise ValueError("Finding limit must be 1..2500")
    if trace is None and action_uses is not None:
        raise ValueError("Action events without a comparison trace have no meaning")

    aa = {_key(o): o for o in left["observations"]}
    bb = {_key(o): o for o in right["observations"]}
    # _key includes turn/phase. A different interpretation of the same
    # checkpoint must not masquerade as a second unconnected observation.
    for rows in (aa, bb):
        if len(rows) != len({(x[0], x[3], x[4]) for x in rows}):
            raise ValueError("Conflicting turn or phase for same review checkpoint")

    counts = dict(exact=0, time_tolerated=0, compatible_ranges=0,
                  conflicts=0, unpaired_a=0, unpaired_b=0)
    findings: list[dict] = []
    for key in sorted(set(aa) | set(bb)):
        lhs, rhs = aa.get(key), bb.get(key)
        if lhs is None:
            result = "unpaired_b"
        elif rhs is None:
            result = "unpaired_a"
        elif lhs["basis"] != rhs["basis"]:
            result = "basis_conflict"
        elif abs(lhs["frame_time_ms"] - rhs["frame_time_ms"]) > frame_tolerance_ms:
            result = "frame_alignment_conflict"
        elif lhs["kind"] in RANGED:
            low = max(lhs["value"]["min"], rhs["value"]["min"])
            high = min(lhs["value"]["max"], rhs["value"]["max"])
            if low > high:
                result = "range_disjoint_conflict"
            elif lhs["value"] != rhs["value"]:
                # Overlap does not mean identical precision, so never
                # manufacture a narrower consensus interval.
                result = "compatible_range_overlap_not_identical"
            else:
                result = ("exact_agreement" if
                          lhs["frame_time_ms"] == rhs["frame_time_ms"]
                          else "same_value_within_frame_tolerance")
        elif lhs["value"] != rhs["value"]:
            result = "visible_value_conflict"
        else:
            result = ("exact_agreement" if lhs["frame_time_ms"] == rhs["frame_time_ms"]
                      else "same_value_within_frame_tolerance")
        if result == "exact_agreement":
            counts["exact"] += 1
        elif result == "same_value_within_frame_tolerance":
            counts["time_tolerated"] += 1
        elif result == "compatible_range_overlap_not_identical":
            counts["compatible_ranges"] += 1
        elif result == "unpaired_a":
            counts["unpaired_a"] += 1
        elif result == "unpaired_b":
            counts["unpaired_b"] += 1
        else:
            counts["conflicts"] += 1
        if result != "exact_agreement" and len(findings) < max_findings:
            findings.append({
                "observation_key": _key_json(key), "classification": result,
                "review_a_value": lhs["value"] if lhs else None,
                "review_b_value": rhs["value"] if rhs else None,
                "review_a_frame_ms": lhs["frame_time_ms"] if lhs else None,
                "review_b_frame_ms": rhs["frame_time_ms"] if rhs else None,
                "review_a_basis": lhs["basis"] if lhs else None,
                "review_b_basis": rhs["basis"] if rhs else None,
            })
    paired = counts["exact"] + counts["time_tolerated"] + counts["compatible_ranges"]
    no_unresolved_review_differences = (
        paired > 0 and counts["conflicts"] == 0 and
        counts["unpaired_a"] == 0 and counts["unpaired_b"] == 0 and
        counts["compatible_ranges"] == 0
    )
    comparison = None
    both_trace_match = False
    if trace is not None:
        left_result = compare_video_observations(
            left, trace, action_uses=action_uses,
            media_digest_locally_checked=media_digest_locally_checked)
        right_result = compare_video_observations(
            right, trace, action_uses=action_uses,
            media_digest_locally_checked=media_digest_locally_checked)
        comparison = {
            "review_a": {
                "observations_checked": left_result["observations_checked"],
                "observations_failed": left_result["observations_failed"],
                "discrepancies": left_result["discrepancies"],
                "truncated_discrepancies": left_result["truncated_discrepancies"],
            },
            "review_b": {
                "observations_checked": right_result["observations_checked"],
                "observations_failed": right_result["observations_failed"],
                "discrepancies": right_result["discrepancies"],
                "truncated_discrepancies": right_result["truncated_discrepancies"],
            },
        }
        both_trace_match = (
            no_unresolved_review_differences and
            left_result["all_provided_observations_match"] and
            right_result["all_provided_observations_match"]
        )
    return {
        "status": "claimed_pair_review_reconciliation_not_game_parity",
        "case_id": left["case_id"],
        "mechanic_case": left["mechanic_case"],
        "source_kind_unverified": left["source"]["kind"],
        "video_media_sha256_claim_unverified": left["source"]["media_sha256"],
        "review_a_claimed_identity": reviewer_a,
        "review_b_claimed_identity": reviewer_b,
        "review_a_annotations_digest_not_signature": _digest(left),
        "review_b_annotations_digest_not_signature": _digest(right),
        "local_media_bytes_digest_checked_not_authenticated": media_digest_locally_checked,
        "frame_tolerance_ms": frame_tolerance_ms,
        "review_counts": counts,
        "paired_observations": paired,
        "review_disagreements_or_missing_annotations": not no_unresolved_review_differences,
        "unresolved_findings": findings,
        "truncated_findings": (
            counts["time_tolerated"] + counts["compatible_ranges"] +
            counts["conflicts"] + counts["unpaired_a"] + counts["unpaired_b"]
            > len(findings)
        ),
        "experimental_trace_comparison_if_supplied": comparison,
        "both_claimed_reviews_consistent_with_experimental_trace_only":
            both_trace_match,
        "consensus_annotation_manifest_automatically_generated": False,
        "reviewer_independence_authenticated": False,
        "video_consent_authenticated": False,
        "whole_three_vs_three_state_compared": False,
        "independently_certified_real_game_parity": False,
        "eligible_for_strategic_ranking": False,
        "warning": ("Identities, rights, media authenticity and manual phase "
                    "alignment are not independently authenticated. Review "
                    "conflicts and unpaired facts require human adjudication; "
                    "agreement with an experimental trace is not Niantic parity."),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Compare two locally annotated accounts of the SAME recording")
    parser.add_argument("--review-a", required=True)
    parser.add_argument("--review-b", required=True)
    parser.add_argument("--reviewer-a", required=True)
    parser.add_argument("--reviewer-b", required=True)
    parser.add_argument("--trace", help="Optional local experimental phase trace")
    parser.add_argument("--action-events", help="Optional local executed-action companion")
    parser.add_argument("--media-file", help="Optional original media for local SHA256 check")
    parser.add_argument("--frame-tolerance-ms", type=int, default=250)
    args = parser.parse_args(argv)
    if _private_file(args.review_a) == _private_file(args.review_b):
        raise ValueError("The same reviewer file cannot be used twice")
    if args.action_events and not args.trace:
        raise ValueError("Action events require an explicit trace")
    left, right = _private_read(args.review_a), _private_read(args.review_b)
    # Validate source agreement before performing any expensive media hash.
    # The user-controlled source fields cannot authenticate consent.
    validate_evidence(left)
    validate_evidence(right)
    media_check = (
        check_local_media_sha256(args.media_file, left["source"]["media_sha256"])
        if args.media_file else False
    )
    result = reconcile_video_reviews(
        left, right, reviewer_a=args.reviewer_a, reviewer_b=args.reviewer_b,
        frame_tolerance_ms=args.frame_tolerance_ms,
        trace=_private_read(args.trace) if args.trace else None,
        action_uses=(parse_action_use_manifest(_private_read(args.action_events))
                     if args.action_events else None),
        media_digest_locally_checked=media_check,
    )
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


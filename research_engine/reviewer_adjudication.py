"""Fail-closed, locally recorded manual adjudication of paired video reviews.

Never manufacture a consensus from overlapping estimates or a simulator
winner. This checks completeness, references and review declarations, not
the authenticity of the video, witnesses, or Niantic game mechanics.
"""
from __future__ import annotations

import argparse
from datetime import date
from hashlib import sha256
import json
import re

from observational_parity import _private_file, _private_read, check_local_media_sha256
from reviewer_reconciliation import _digest, _review_id, reconcile_video_reviews


HEX_SHA256 = re.compile(r"^[0-9a-f]{64}$")
DECISIONS = frozenset({"select_review_a", "select_review_b",
                       "exclude_as_unobservable", "unresolved"})


def _finding_digest(finding: dict) -> str:
    return _digest(finding)


def adjudicate_review_pair(left: dict, right: dict, manifest: dict) -> dict:
    """Require a manifest entry for *every* non-identical reviewer observation.

    The two originals and their report are recomputed, not accepted from a
    caller-edited consensus. Selections require a frame and explanatory note.
    An unresolved or excluded fact is NOT mechanically rewritten to a value.
    """
    if type(manifest) is not dict or set(manifest) != {
        "schema_version", "case_id", "adjudicated_on", "reviewer_a",
        "reviewer_b", "adjudicator_id", "review_a_sha256",
        "review_b_sha256", "frame_tolerance_ms", "resolutions",
    } or type(manifest["schema_version"]) is not int or (
        manifest["schema_version"] != 1
    ):
        raise ValueError("Invalid adjudication manifest schema")
    for field in ("review_a_sha256", "review_b_sha256"):
        if (type(manifest[field]) is not str
                or not HEX_SHA256.fullmatch(manifest[field])):
            raise ValueError("Invalid review digest")
    if manifest["review_a_sha256"] != _digest(left) or (
            manifest["review_b_sha256"] != _digest(right)):
        raise ValueError("Adjudication refers to changed reviewer annotations")
    a = _review_id(manifest["reviewer_a"])
    b = _review_id(manifest["reviewer_b"])
    c = _review_id(manifest["adjudicator_id"])
    if c in (a, b):
        raise ValueError("Declared adjudicator must differ from both reviewers")
    if (type(manifest["frame_tolerance_ms"]) is not int or
            not 0 <= manifest["frame_tolerance_ms"] <= 2000):
        raise ValueError("Explicit 0..2000ms frame tolerance required")
    if type(manifest["adjudicated_on"]) is not str:
        raise ValueError("Valid adjudication date required")
    try:
        when = date.fromisoformat(manifest["adjudicated_on"])
    except ValueError as exc:
        raise ValueError("Valid adjudication date required") from exc
    pair = reconcile_video_reviews(
        left, right, reviewer_a=a, reviewer_b=b,
        max_findings=2500, frame_tolerance_ms=manifest["frame_tolerance_ms"],
    )
    if c in {_review_id(i) for i in left["source"]["reviewer_ids"]}:
        raise ValueError("Adjudicator cannot be an originally declared reviewer")
    if manifest["case_id"] != pair["case_id"] or type(manifest["case_id"]) is not str:
        raise ValueError("Case id changed during adjudication")
    if when < date.fromisoformat(left["observed_date"]):
        raise ValueError("Adjudication predates the claimed observation")
    if pair["truncated_findings"]:
        raise ValueError("Full discrepancy list exceeds adjudication budget")
    outstanding = {_finding_digest(x): x for x in pair["unresolved_findings"]}
    if len(outstanding) != len(pair["unresolved_findings"]):
        raise ValueError("Duplicate discrepancy fingerprints; require manual reannotation")
    resolutions = manifest["resolutions"]
    if type(resolutions) is not list or len(resolutions) > 2500:
        raise ValueError("Adjudication decisions must be bounded JSON array")
    used = set()
    counts = {k: 0 for k in sorted(DECISIONS)}
    selected = []
    for row in resolutions:
        if type(row) is not dict or set(row) != {
            "finding_sha256", "decision", "evidence_frame_time_ms", "reason",
        }:
            raise ValueError("Invalid adjudication decision object")
        key, decision = row["finding_sha256"], row["decision"]
        if (type(key) is not str or not HEX_SHA256.fullmatch(key)
                or key not in outstanding or key in used):
            raise ValueError("Adjudication includes missing, changed or duplicate finding")
        if type(decision) is not str or decision not in DECISIONS:
            raise ValueError("Unknown adjudication decision")
        note = row["reason"]
        if type(note) is not str or len(note.strip()) < 12 or len(note) > 2000:
            raise ValueError("Explain each adjudication decision with a review note")
        frame = row["evidence_frame_time_ms"]
        if decision in ("select_review_a", "select_review_b"):
            if type(frame) is not int or not 0 <= frame <= 86400000:
                raise ValueError("Selecting a review requires a cited video frame")
            side = "review_a" if decision == "select_review_a" else "review_b"
            if outstanding[key][side + "_value"] is None:
                raise ValueError("Cannot select an absent reviewer's observation")
            selected.append({
                "observation_key": outstanding[key]["observation_key"],
                "selection_claim_only": side,
                "evidence_frame_time_ms_claim": frame,
            })
        elif frame is not None and (
                type(frame) is not int or not 0 <= frame <= 86400000):
            raise ValueError("Invalid optional video frame reference")
        used.add(key)
        counts[decision] += 1
    if used != set(outstanding):
        raise ValueError("Missing manual adjudication for one or more reviewer differences")
    if sum(counts.values()) != len(outstanding):
        raise ValueError("Incomplete manual resolution accounting")
    return {
        "status": "manually_declared_review_resolution_not_certified",
        "case_id": pair["case_id"],
        "original_review_a_sha256": _digest(left),
        "original_review_b_sha256": _digest(right),
        "adjudication_manifest_sha256_not_signature": _digest(manifest),
        "adjudicator_id_claim_unverified": manifest["adjudicator_id"],
        "adjudication_date_claim": manifest["adjudicated_on"],
        "frame_tolerance_ms": manifest["frame_tolerance_ms"],
        "different_observations_requiring_resolution": len(outstanding),
        "decisions": counts,
        "manual_selections_claims_not_verified": selected,
        "all_original_differences_accounted_for": True,
        "review_difference_free": len(outstanding) == 0,
        "all_differences_resolved_or_excluded": (
            counts["unresolved"] == 0),
        "reconciled_evidence_manifest_automatically_created": False,
        "original_annotations_modified": False,
        "independent_adjudicator_identity_authenticated": False,
        "video_frame_support_independently_checked": False,
        "independently_certified_real_game_parity": False,
        "eligible_for_strategic_ranking": False,
        "warning": ("Manual frame references and reviewer identities remain "
                    "declared, not authenticated. Dispositions neither generate "
                    "a consensus fixture nor verify real-game mechanics."),
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Audit a manual resolution log against unchanged original reviews")
    parser.add_argument("--review-a", required=True)
    parser.add_argument("--review-b", required=True)
    parser.add_argument("--adjudication", required=True)
    parser.add_argument("--media-file",
                        help="Optional read-only local original video SHA256 check")
    args = parser.parse_args(argv)
    paths = [_private_file(x) for x in (
        args.review_a, args.review_b, args.adjudication)]
    if len(set(paths)) != len(paths):
        raise ValueError("Review and adjudication files must be distinct")
    a, b, manifest = (_private_read(str(p)) for p in paths)
    output = adjudicate_review_pair(a, b, manifest)
    if args.media_file:
        check_local_media_sha256(
            args.media_file, a["source"]["media_sha256"])
        output["local_original_media_bytes_checked_not_authenticated"] = True
    else:
        output["local_original_media_bytes_checked_not_authenticated"] = False
    print(json.dumps(output, sort_keys=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

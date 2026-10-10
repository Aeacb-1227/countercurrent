"""Synthetic-only tests. No authenticated footage or owner information."""
import copy
from hashlib import sha256
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from reviewer_reconciliation import _digest, reconcile_video_reviews
from reviewer_adjudication import (adjudicate_review_pair, _finding_digest,
                                   prepare_unresolved_adjudication,
                                   main as adjudication_cli)
from heldout_evidence_audit import audit_holdout_partition, main as partition_cli
from test_reviewer_reconciliation import fixture


def review_pair():
    a, b = fixture(), fixture()
    b["observations"][0]["value"] = "another_observed_species"
    b["observations"][4]["value"] = {"min": 100, "max": 300}
    b["observations"][-1]["frame_time_ms"] += 100
    return a, b


def adjudication(a, b):
    pair = reconcile_video_reviews(
        a, b, reviewer_a="mock-reviewer-a", reviewer_b="mock-reviewer-b",
        max_findings=2500)
    return {
        "schema_version": 1,
        "case_id": a["case_id"],
        "adjudicated_on": "2026-10-10",
        "reviewer_a": "mock-reviewer-a",
        "reviewer_b": "mock-reviewer-b",
        "adjudicator_id": "independent-claimed-third",
        "review_a_sha256": _digest(a),
        "review_b_sha256": _digest(b),
        "frame_tolerance_ms": 250,
        "resolutions": [
            {"finding_sha256": _finding_digest(f), "decision": "unresolved",
             "evidence_frame_time_ms": None,
             "reason": "The local recording needs an additional manual review"}
            for f in pair["unresolved_findings"]
        ],
    }


def sha(label):
    return sha256(label.encode("utf-8")).hexdigest()


def evidence(case, day, role, creator, original, *,
             uploader=None, media=None, root=None, parents=None,
             source="human_gbl_recording", tuning=False, ref=None):
    return {
        "case_id": case, "observed_date": day, "split": role,
        "source_kind": source,
        "rights_claim": ("private_owner_consent" if source == "human_gbl_recording"
                         else "synthetic_test" if source == "synthetic"
                         else "source_only_external"),
        "original_recording_id": original,
        "original_media_sha256": root or sha("raw-"+original),
        "media_sha256": media or sha("media-"+case),
        "creator_id": creator,
        "uploader_id": uploader or "uploader-"+creator,
        "source_reference": ref or "local-"+case,
        "parent_media_sha256s": [] if parents is None else parents,
        "used_for_mechanics_tuning": tuning,
    }


def partition(*rows):
    return {"schema_version": 1, "cases": list(rows)}


class AdjudicationTests(unittest.TestCase):
    def test_pending_checklist_generator_never_invents_video_conclusions(self):
        a, b = review_pair()
        checklist = prepare_unresolved_adjudication(
            a, b, reviewer_a="mock-reviewer-a", reviewer_b="mock-reviewer-b",
            adjudicator_id="claimed-independent-third",
            adjudicated_on="2026-10-10",
        )
        self.assertEqual(len(checklist["resolutions"]), 3)
        self.assertTrue(all(x["decision"] == "unresolved" and
                            x["evidence_frame_time_ms"] is None
                            for x in checklist["resolutions"]))
        outcome = adjudicate_review_pair(a, b, checklist)
        self.assertFalse(outcome["all_differences_resolved_or_excluded"])
        self.assertFalse(outcome["independently_certified_real_game_parity"])
        with self.assertRaisesRegex(ValueError, "adjudicator must differ"):
            prepare_unresolved_adjudication(
                a, b, reviewer_a="mock-reviewer-a", reviewer_b="mock-reviewer-b",
                adjudicator_id="mock-reviewer-a",
                adjudicated_on="2026-10-10")

    def test_incomplete_conflicts_fail_closed_and_do_not_auto_merge(self):
        a, b = review_pair()
        m = adjudication(a, b)
        result = adjudicate_review_pair(a, b, m)
        self.assertTrue(result["all_original_differences_accounted_for"])
        self.assertEqual(result["decisions"]["unresolved"], 3)
        self.assertFalse(result["all_differences_resolved_or_excluded"])
        self.assertFalse(result["reconciled_evidence_manifest_automatically_created"])
        self.assertFalse(result["independent_adjudicator_identity_authenticated"])
        self.assertFalse(result["independently_certified_real_game_parity"])
        self.assertFalse(result["eligible_for_strategic_ranking"])

    def test_source_rewrites_and_manifest_digests_rejected(self):
        a, b = review_pair()
        m = adjudication(a, b)
        altered = copy.deepcopy(a)
        altered["observations"][0]["value"] = "tampered"
        with self.assertRaisesRegex(ValueError, "changed reviewer"):
            adjudicate_review_pair(altered, b, m)
        m["review_b_sha256"] = "b" * 64
        with self.assertRaisesRegex(ValueError, "changed reviewer"):
            adjudicate_review_pair(a, b, m)
        m["review_b_sha256"] = "INVALID"
        with self.assertRaisesRegex(ValueError, "review digest"):
            adjudicate_review_pair(a, b, m)

    def test_every_difference_requires_unique_explicit_disposition(self):
        a, b = review_pair()
        m = adjudication(a, b)
        missing = copy.deepcopy(m)
        missing["resolutions"].pop()
        with self.assertRaisesRegex(ValueError, "Missing manual"):
            adjudicate_review_pair(a, b, missing)
        duplicate = copy.deepcopy(m)
        duplicate["resolutions"][1] = duplicate["resolutions"][0]
        with self.assertRaisesRegex(ValueError, "duplicate finding"):
            adjudicate_review_pair(a, b, duplicate)
        injected = copy.deepcopy(m)
        injected["resolutions"][0]["finding_sha256"] = "f" * 64
        with self.assertRaisesRegex(ValueError, "changed or duplicate"):
            adjudicate_review_pair(a, b, injected)

    def test_review_choice_requires_video_reference_and_explanation(self):
        a, b = review_pair()
        m = adjudication(a, b)
        first = m["resolutions"][0]
        first["decision"] = "select_review_a"
        with self.assertRaisesRegex(ValueError, "cited video frame"):
            adjudicate_review_pair(a, b, m)
        first["evidence_frame_time_ms"] = 350
        first["reason"] = "The declared frame appears to show reviewer A's direct observation"
        result = adjudicate_review_pair(a, b, m)
        self.assertEqual(result["decisions"]["select_review_a"], 1)
        self.assertEqual(result["manual_selections_claims_not_verified"][0]
                         ["evidence_frame_time_ms_claim"], 350)
        self.assertFalse(result["video_frame_support_independently_checked"])
        for value in (True, -1, "350", 86400001):
            first["evidence_frame_time_ms"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                adjudicate_review_pair(a, b, m)
        first["evidence_frame_time_ms"] = 350
        first["reason"] = "seen"
        with self.assertRaisesRegex(ValueError, "review note"):
            adjudicate_review_pair(a, b, m)

    def test_unpaired_review_cannot_be_selected_as_observation(self):
        a, b = fixture(), fixture()
        b["observations"].pop()
        m = adjudication(a, b)
        self.assertEqual(len(m["resolutions"]), 1)
        m["resolutions"][0].update(
            decision="select_review_b",
            evidence_frame_time_ms=400,
            reason="I manually searched the exact recording for this event",
        )
        with self.assertRaisesRegex(ValueError, "absent review"):
            adjudicate_review_pair(a, b, m)
        m["resolutions"][0]["decision"] = "select_review_a"
        output = adjudicate_review_pair(a, b, m)
        self.assertEqual(output["decisions"]["select_review_a"], 1)
        self.assertFalse(output["video_frame_support_independently_checked"])

    def test_adjudication_tolerance_is_pinned_not_implicitly_changed(self):
        a, b = review_pair()
        m = adjudication(a, b)
        m["frame_tolerance_ms"] = 50
        # A previously tolerated 100ms drift becomes a different discrepancy,
        # so the stale per-finding digests cannot silently pass.
        with self.assertRaisesRegex(ValueError, "changed"):
            adjudicate_review_pair(a, b, m)
        for bad in (True, -1, 2001, "250"):
            m["frame_tolerance_ms"] = bad
            with self.subTest(value=bad), self.assertRaises(ValueError):
                adjudicate_review_pair(a, b, m)

    def test_date_reviewer_and_format_fail_closed(self):
        a, b = review_pair()
        m = adjudication(a, b)
        for field, value in (
            ("adjudicated_on", "2026-10-09"),
            ("adjudicated_on", "yesterday"),
            ("adjudicator_id", "mock-reviewer-b"),
            ("adjudicator_id", "mock-reviewer-a"),
            ("case_id", "another-case"),
        ):
            wrong = copy.deepcopy(m)
            wrong[field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                adjudicate_review_pair(a, b, wrong)
        m["adjudicator_id"] = "independent-claimed-third"
        m["resolutions"][0]["decision"] = "invalid_policy"
        with self.assertRaisesRegex(ValueError, "Unknown adjudication"):
            adjudicate_review_pair(a, b, m)

    def test_identical_reviews_need_no_artificial_resolutions(self):
        a = fixture()
        m = adjudication(a, copy.deepcopy(a))
        self.assertEqual(m["resolutions"], [])
        output = adjudicate_review_pair(a, copy.deepcopy(a), m)
        self.assertTrue(output["review_difference_free"])
        self.assertTrue(output["all_differences_resolved_or_excluded"])
        self.assertFalse(output["independently_certified_real_game_parity"])

    def test_local_adjudication_cli_writes_no_originals(self):
        a, b = review_pair()
        m = adjudication(a, b)
        with tempfile.TemporaryDirectory() as temp:
            paths = [Path(temp) / p for p in ("one.json", "two.json", "review.json")]
            for file, obj in zip(paths, (a, b, m)):
                file.write_text(json.dumps(obj), encoding="utf-8")
            before = [file.read_bytes() for file in paths]
            template_output = io.StringIO()
            with redirect_stdout(template_output):
                self.assertEqual(adjudication_cli([
                    "--review-a", str(paths[0]), "--review-b", str(paths[1]),
                    "--prepare-unresolved-template",
                    "--reviewer-a", "mock-reviewer-a",
                    "--reviewer-b", "mock-reviewer-b",
                    "--adjudicator-id", "third-claimed-adjudicator",
                    "--adjudicated-on", "2026-10-10",
                ]), 0)
            template = json.loads(template_output.getvalue())
            self.assertTrue(all(x["decision"] == "unresolved"
                                for x in template["resolutions"]))
            self.assertEqual(template["review_a_sha256"], _digest(a))
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(adjudication_cli([
                    "--review-a", str(paths[0]), "--review-b", str(paths[1]),
                    "--adjudication", str(paths[2]),
                ]), 0)
            self.assertFalse(json.loads(output.getvalue())
                             ["independently_certified_real_game_parity"])
            self.assertEqual([file.read_bytes() for file in paths], before)
            with self.assertRaisesRegex(ValueError, "distinct"):
                adjudication_cli([
                    "--review-a", str(paths[0]), "--review-b", str(paths[0]),
                    "--adjudication", str(paths[2]),
                ])
            with self.assertRaisesRegex(ValueError, "Git checkout"):
                adjudication_cli([
                    "--review-a", str(Path(__file__).resolve().parent.parent / "README.md"),
                    "--review-b", str(paths[1]), "--adjudication", str(paths[2]),
                ])


class HeldoutTests(unittest.TestCase):
    def cases(self):
        return partition(
            evidence("train", "2026-09-12", "training", "alice", "battle-one"),
            evidence("test", "2026-10-10", "holdout", "bob", "battle-two"),
        )

    def test_declared_clean_split_never_self_certifies(self):
        result = audit_holdout_partition(self.cases())
        self.assertTrue(result["declared_partition_passed"])
        self.assertEqual(result["split_counts"]["holdout"], 1)
        self.assertTrue(result[
            "unlinked_reencodes_and_undeclared_cross_upload_duplicates_remain_possible"])
        self.assertFalse(result["evidence_identity_or_permission_independently_authenticated"])
        self.assertFalse(result["independently_certified_real_game_parity"])
        self.assertFalse(result["eligible_for_strategic_ranking"])

    def test_transitive_parent_and_recoded_origin_copies_leak_across_splits(self):
        base = self.cases()
        base["cases"][1]["creator_id"] = "another-creator"
        base["cases"][1]["uploader_id"] = "another-uploader"
        base["cases"][1]["parent_media_sha256s"] = [base["cases"][0]["media_sha256"]]
        result = audit_holdout_partition(base)
        self.assertFalse(result["declared_partition_passed"])
        self.assertEqual(result["findings"][0]["kind"],
                         "shared_recording_or_creator_cross_split")
        # A chain shared via an intermediate variant must also contaminate.
        middle = evidence("middle", "2026-09-21", "training",
                          "charlie", "battle-three",
                          parents=[base["cases"][0]["media_sha256"]])
        base["cases"][1]["parent_media_sha256s"] = [middle["media_sha256"]]
        base["cases"].insert(1, middle)
        self.assertFalse(audit_holdout_partition(base)["declared_partition_passed"])

    def test_creator_uploader_hash_and_source_aliases_all_block(self):
        for field in ("creator_id", "uploader_id", "original_recording_id",
                      "original_media_sha256", "media_sha256",
                      "source_reference"):
            data = self.cases()
            data["cases"][1][field] = data["cases"][0][field]
            result = audit_holdout_partition(data)
            with self.subTest(field=field):
                self.assertFalse(result["declared_partition_passed"])
                self.assertTrue(any(x["kind"] == "shared_recording_or_creator_cross_split"
                                    for x in result["findings"]))

    def test_strict_date_splits_and_training_exposure(self):
        data = self.cases()
        data["cases"][1]["observed_date"] = "2026-09-12"
        self.assertTrue(any(x["kind"] == "strict_calendar_holdout_order_violated"
                            for x in audit_holdout_partition(data)["findings"]))
        data = self.cases()
        data["cases"][1]["used_for_mechanics_tuning"] = True
        self.assertTrue(any(x["kind"] == "holdout_already_exposed_to_mechanics_tuning"
                            for x in audit_holdout_partition(data)["findings"]))
        data = self.cases()
        data["cases"].insert(1, evidence("validate", "2026-09-30",
                        "validation", "charlie", "battle-three"))
        self.assertTrue(audit_holdout_partition(data)["declared_partition_passed"])
        data["cases"][1]["observed_date"] = "2026-10-11"
        self.assertFalse(audit_holdout_partition(data)["declared_partition_passed"])

    def test_missing_role_and_duplicate_case_are_rejected(self):
        data = self.cases()
        data["cases"][1]["split"] = "validation"
        self.assertFalse(audit_holdout_partition(data)["declared_partition_passed"])
        data = self.cases()
        data["cases"][1]["case_id"] = "train"
        self.assertTrue(any(x["kind"] == "duplicate_case_id"
                            for x in audit_holdout_partition(data)["findings"]))
        data = self.cases()
        data["cases"][1]["original_recording_id"] = "battle-one"
        self.assertTrue(any(x["kind"] == "same_original_identity_conflicting_raw_hash"
                            for x in audit_holdout_partition(data)["findings"]))

    def test_wrong_json_source_permissions_and_unknowns_fail_closed(self):
        invalid = [
            ("case_id", "unknown"),
            ("creator_id", ""),
            ("uploader_id", "?"),
            ("media_sha256", "not_a_sha"),
            ("parent_media_sha256s", ["x"]),
            ("parent_media_sha256s", [sha("x"), sha("x")]),
            ("used_for_mechanics_tuning", "false"),
            ("split", "production"),
            ("observed_date", "tomorrow"),
            ("rights_claim", "synthetic_test"),
            ("source_kind", "invented_human"),
        ]
        for field, value in invalid:
            data = self.cases()
            data["cases"][0][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                audit_holdout_partition(data)
        data = self.cases()
        data["schema_version"] = True
        with self.assertRaises(ValueError):
            audit_holdout_partition(data)

    def test_synthetic_partitions_remain_only_test_hypotheses(self):
        data = partition(
            evidence("test_synthetic_train", "2026-09-01", "training",
                     "bot-a", "synthetic-one", source="synthetic"),
            evidence("test_synthetic_holdout", "2026-10-01", "holdout",
                     "bot-b", "synthetic-two", source="synthetic"),
        )
        result = audit_holdout_partition(data)
        self.assertTrue(result["declared_partition_passed"])
        self.assertEqual(result["source_kind_counts"]["synthetic"], 2)
        self.assertFalse(result["independently_certified_real_game_parity"])

    def test_local_cli_exit_status_and_no_checkout_source_reads(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "partition.json"
            path.write_text(json.dumps(self.cases()), encoding="utf-8")
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(partition_cli(["--manifest", str(path)]), 0)
            self.assertTrue(json.loads(output.getvalue())["declared_partition_passed"])
            bad = self.cases()
            bad["cases"][1]["creator_id"] = bad["cases"][0]["creator_id"]
            path.write_text(json.dumps(bad), encoding="utf-8")
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(partition_cli(["--manifest", str(path)]), 2)
            self.assertFalse(json.loads(output.getvalue())["declared_partition_passed"])
            with self.assertRaisesRegex(ValueError, "Git checkout"):
                partition_cli(["--manifest", str(Path(__file__).resolve().parent.parent
                                                  / "README.md")])


if __name__ == "__main__":
    unittest.main()

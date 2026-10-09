"""Offline regression tests for CPM provenance monitoring, not live parity."""
import copy
import unittest

from countercurrent.cpm_source_monitor import (
    SOURCE_REFERENCE, MAX_SOURCE_BYTES, compare_cpm_source,
    git_blob_sha, validate_cpm_reference,
)


def pinned(source_bytes=b"CPM source test fixture"):
    return {
        "source": SOURCE_REFERENCE,
        "upstream_blob_sha": git_blob_sha(source_bytes),
        "level_start": 1,
        "level_step": 0.5,
        "values": [(i + 1) / 120 for i in range(109)],
    }


class CpmSourceMonitorTests(unittest.TestCase):
    def test_exact_raw_git_blob_digest(self):
        # Published Git hashing convention, independently reproducible.
        self.assertEqual(git_blob_sha(b"hello\n"),
                         "ce013625030ba8dba906f756967f9e9ca394464a")

    def test_matching_source_does_not_signal_change(self):
        body = b"CPM source test fixture"
        check = compare_cpm_source(pinned(body), body)
        self.assertFalse(check["changed"])
        self.assertEqual(check["observed_blob_sha"], check["pinned_blob_sha"])

    def test_modified_source_requires_review_even_when_game_master_unchanged(self):
        original = b"CPM source test fixture"
        check = compare_cpm_source(pinned(original), original + b" new code")
        self.assertTrue(check["changed"])
        self.assertNotEqual(check["observed_blob_sha"], check["pinned_blob_sha"])

    def test_rejects_suspicious_table_shape(self):
        reference = pinned()
        reference["values"] = reference["values"][:-1]
        with self.assertRaisesRegex(ValueError, "109"):
            validate_cpm_reference(reference)

    def test_rejects_corrupt_multiplier(self):
        for corrupt in (float("nan"), float("inf"), -0.1, True, 100):
            with self.subTest(corrupt=corrupt):
                reference = pinned()
                reference["values"][4] = corrupt
                with self.assertRaises(ValueError):
                    validate_cpm_reference(reference)

    def test_rejects_invalid_sha_and_source(self):
        ref = pinned()
        ref["upstream_blob_sha"] = "unsafe"
        with self.assertRaisesRegex(ValueError, "SHA"):
            validate_cpm_reference(ref)
        ref = pinned()
        ref["source"] = "https://example.com/untrusted.js"
        with self.assertRaisesRegex(ValueError, "provenance"):
            validate_cpm_reference(ref)

    def test_rejects_nonmonotonic_table(self):
        ref = pinned()
        ref["values"][10] = ref["values"][9]
        with self.assertRaisesRegex(ValueError, "increase"):
            validate_cpm_reference(ref)

    def test_fails_closed_for_absent_or_oversized_source(self):
        ref = pinned()
        for raw in (b"", b"x" * (MAX_SOURCE_BYTES + 1)):
            with self.assertRaises(ValueError):
                compare_cpm_source(ref, raw)

    def test_committed_reference_schema(self):
        from json import loads
        from countercurrent.cpm_source_monitor import PINNED_CPM_PATH
        ref = loads(PINNED_CPM_PATH.read_text(encoding="utf-8"))
        validate_cpm_reference(ref)


if __name__ == "__main__":
    unittest.main()

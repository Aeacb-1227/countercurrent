import unittest
from countercurrent.alert_report import build_report, report_issue_key
from countercurrent.cpm_source_monitor import SOURCE_REFERENCE


class ReportTests(unittest.TestCase):
    def setup(self):
        return {"pokemon":{"added":[],"removed":[],"modified":[]},
                "moves":{"added":[],"removed":[],"modified":[]},
                "sections":{"added":[],"removed":[],"modified":[]}}

    def manifest(self):
        return {"sha256":"a"*64,"upstream_timestamp":"2026-10-09 12:00",
                "species_count":1751,"move_count":352}

    def test_no_change_emits_no_alert(self):
        changed, report = build_report(self.setup(),self.manifest())
        self.assertFalse(changed)
        self.assertIn("No changes",report)

    def test_new_pokemon_does_not_mean_playable(self):
        diff=self.setup()
        diff["pokemon"]["added"].append("new_species")
        changed, report=build_report(diff,self.manifest())
        self.assertTrue(changed)
        self.assertIn("new_species",report)
        self.assertIn("does not prove release",report)

    def test_modified_move_alert_and_truncation(self):
        diff=self.setup()
        diff["moves"]["modified"]=["A","B","C"]
        changed,report=build_report(diff,self.manifest(),limit=2)
        self.assertTrue(changed)
        self.assertIn("Modified (3)",report)
        self.assertIn("1 additional",report)

    def test_cup_or_rules_only_change_creates_alert(self):
        diff=self.setup()
        diff["sections"]["modified"]=["cups", "formats", "settings"]
        changed,report=build_report(diff,self.manifest())
        self.assertTrue(changed)
        self.assertIn("Sections",report)
        self.assertIn("cups",report)
        self.assertIn("formats",report)
        self.assertIn("settings",report)

    def test_malformed_diff_rejected(self):
        diff=self.setup()
        diff["moves"]["added"]="not-an-array"
        with self.assertRaises(ValueError):
            build_report(diff,self.manifest())


    def attach_cpm(self, diff, manifest, *, changed=True):
        review = {
            "source_url": SOURCE_REFERENCE,
            "pinned_blob_sha": "a" * 40,
            "observed_blob_sha": ("b" if changed else "a") * 40,
            "changed": changed,
        }
        diff["reference_sources"] = {"cpm_source": review}
        manifest["cpm_source"] = review
        return review

    def test_changed_cpm_implementation_alone_triggers_review(self):
        diff = self.setup()
        manifest = self.manifest()
        self.attach_cpm(diff, manifest)
        changed, report = build_report(diff, manifest)
        self.assertTrue(changed)
        self.assertIn("CP multiplier provenance requires review", report)
        self.assertIn("does **not** prove", report)
        self.assertNotIn("## Pokemon", report)
        self.assertNotIn("## Moves", report)

    def test_unchanged_cpm_source_does_not_trigger_review(self):
        diff = self.setup()
        manifest = self.manifest()
        self.attach_cpm(diff, manifest, changed=False)
        changed, report = build_report(diff, manifest)
        self.assertFalse(changed)
        self.assertIn("No changes", report)

    def test_independent_cpm_version_affects_review_issue_dedup(self):
        diff = self.setup()
        manifest = self.manifest()
        review = self.attach_cpm(diff, manifest)
        key_old = report_issue_key(manifest)
        next_manifest = {**manifest, "cpm_source": {
            **review, "observed_blob_sha": "c" * 40}}
        self.assertNotEqual(key_old, report_issue_key(next_manifest))
        self.assertEqual(key_old, report_issue_key(manifest))

    def test_rejects_incoherent_cpm_review(self):
        diff = self.setup()
        manifest = self.manifest()
        review = self.attach_cpm(diff, manifest)
        review["changed"] = False
        with self.assertRaisesRegex(ValueError, "Incoherent"):
            build_report(diff, manifest)
        review["changed"] = True
        del manifest["cpm_source"]
        with self.assertRaisesRegex(ValueError, "does not match"):
            build_report(diff, manifest)

    def test_rejects_cpm_report_missing_from_diff(self):
        manifest = self.manifest()
        manifest["cpm_source"] = {"pinned_blob_sha": "a" * 40}
        with self.assertRaisesRegex(ValueError, "missing from diff"):
            build_report(self.setup(), manifest)

if __name__=="__main__":
    unittest.main()

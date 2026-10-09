import unittest
from countercurrent.alert_report import build_report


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


if __name__=="__main__":
    unittest.main()

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from countercurrent.source_monitor import validate, changes, manifest

def sample():
    return {
        "timestamp":"fixture",
        "pokemon":[{"speciesId":f"p{i}","baseStats":{"atk":100,"def":100,"hp":100},
                    "types":["normal"],"released":True,"defaultIVs":{"cp1500":[20,0,0,0]},
                    "fastMoves":["m1"],"chargedMoves":["m2"]} for i in range(1100)],
        "moves":[{"moveId":f"m{i}","type":"normal","power":1,
                  "energy":10,"energyGain":0,"turns":1} for i in range(300)],
    }

class SourceMonitorTests(unittest.TestCase):
    def test_valid_fixture(self):
        validate(sample())
    def test_rejects_truncated_upstream(self):
        d=sample()
        d["pokemon"]=d["pokemon"][:100]
        with self.assertRaises(ValueError):
            validate(d)
    def test_detects_addition_and_move_update(self):
        x=sample()
        y=json.loads(json.dumps(x))
        y["pokemon"].append({**y["pokemon"][0], "speciesId":"new"})
        y["moves"][0]["power"]=20
        result=changes(x,y)
        self.assertEqual(result["pokemon"]["added"],["new"])
        self.assertEqual(result["moves"]["modified"],["m0"])
    def test_only_rules_changes_are_detected(self):
        x=sample()
        x["cups"]={"some_cup":{"allowed":["water"]}}
        x["formats"]={"great":{"cp":1500}}
        x["settings"]={"switch_timer":50}
        y=json.loads(json.dumps(x))
        y["cups"]["some_cup"]["allowed"]=["grass"]
        y["formats"]["great"]["cp"]=2500
        y["settings"]["switch_timer"]=40
        d=changes(x,y)
        self.assertEqual(d["pokemon"],{"added":[],"removed":[],"modified":[]})
        self.assertEqual(d["moves"],{"added":[],"removed":[],"modified":[]})
        self.assertEqual(d["sections"]["modified"],["cups","formats","settings"])

    def test_new_unknown_section_and_removed_section_detected(self):
        x=sample()
        x["existingRules"]={"a":1}
        y=json.loads(json.dumps(x))
        del y["existingRules"]
        y["future_rules"]={"mechanic":True}
        self.assertEqual(changes(x,y)["sections"],
                         {"added":["future_rules"],"removed":["existingRules"],"modified":[]})

    def test_timestamp_only_is_not_a_material_mechanics_change(self):
        x=sample()
        y=json.loads(json.dumps(x))
        y["timestamp"]="different time"
        self.assertFalse(any(changes(x,y)[k][kind]
                   for k in ("pokemon","moves","sections")
                   for kind in ("added","removed","modified")))

    def test_rejects_unknown_move(self):
        x = sample()
        x["pokemon"][0]["chargedMoves"] = ["DOES_NOT_EXIST"]
        with self.assertRaisesRegex(ValueError, "unknown move"):
            validate(x)

    def test_rejects_invalid_energy_cost(self):
        x = sample()
        x["moves"][0]["energy"] = -5
        with self.assertRaisesRegex(ValueError, "Invalid energy"):
            validate(x)

    def test_rejects_injected_upstream_identifier(self):
        d = sample()
        d["pokemon"][0]["speciesId"] = "bad`id"
        with self.assertRaisesRegex(ValueError, "Unsafe or malformed"):
            validate(d)

    def test_manifest_hash_exact(self):
        d=sample()
        raw=json.dumps(d).encode()
        self.assertEqual(manifest(d,raw)["species_count"],1100)
        self.assertEqual(len(manifest(d,raw)["sha256"]),64)


    def test_cpm_only_end_to_end_offline_generates_review_alert(self):
        from countercurrent import source_monitor
        from countercurrent.alert_report import build_report, report_issue_key
        from countercurrent.cpm_source_monitor import SOURCE_REFERENCE

        pinned = sample()
        cpm = {
            "source_url": SOURCE_REFERENCE,
            "pinned_blob_sha": "a" * 40,
            "observed_blob_sha": "b" * 40,
            "changed": True,
        }
        with tempfile.TemporaryDirectory() as tmp:
            old_dir = Path.cwd()
            try:
                os.chdir(tmp)
                Path("data/pvpoke").mkdir(parents=True)
                Path("data/pvpoke/gamemaster.json").write_text(json.dumps(pinned))
                with (patch("countercurrent.source_monitor.fetch_json",
                            return_value=(pinned, json.dumps(pinned).encode())),
                      patch("countercurrent.source_monitor.inspect_pinned_cpm_source",
                            return_value=cpm),
                      patch("sys.argv", ["source_monitor",
                                         "--output", "build/source-monitor"])):
                    source_monitor.main()
                output = Path("build/source-monitor")
                diff = json.loads((output / "diff.json").read_text())
                manifest = json.loads((output / "current-manifest.json").read_text())
                self.assertEqual(diff["pokemon"],
                                 {"added": [], "removed": [], "modified": []})
                self.assertEqual(diff["moves"],
                                 {"added": [], "removed": [], "modified": []})
                self.assertEqual(diff["reference_sources"]["cpm_source"], cpm)
                self.assertEqual(manifest["cpm_source"], cpm)
                self.assertEqual(json.loads((output/"cpm-source-review.json").read_text()), cpm)
                changed, report = build_report(diff, manifest)
                self.assertTrue(changed)
                self.assertIn("multiplier provenance requires review", report)
                self.assertEqual(len(report_issue_key(manifest)), 31)
            finally:
                os.chdir(old_dir)


if __name__=="__main__":
    unittest.main()

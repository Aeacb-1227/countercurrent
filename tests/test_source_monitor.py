import json
import unittest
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

if __name__=="__main__":
    unittest.main()

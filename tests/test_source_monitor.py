import json
import unittest
from countercurrent.source_monitor import validate, changes, manifest

def sample():
    return {
        "timestamp":"fixture",
        "pokemon":[{"speciesId":f"p{i}","baseStats":{"atk":100,"def":100,"hp":100},"fastMoves":["m1"],"chargedMoves":["m2"]} for i in range(1100)],
        "moves":[{"moveId":f"m{i}","type":"normal","power":1} for i in range(300)],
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
        y["pokemon"].append({"speciesId":"new","baseStats":{},"fastMoves":[],"chargedMoves":[]})
        y["moves"][0]["power"]=20
        result=changes(x,y)
        self.assertEqual(result["pokemon"]["added"],["new"])
        self.assertEqual(result["moves"]["modified"],["m0"])
    def test_manifest_hash_exact(self):
        d=sample()
        raw=json.dumps(d).encode()
        self.assertEqual(manifest(d,raw)["species_count"],1100)
        self.assertEqual(len(manifest(d,raw)["sha256"]),64)

if __name__=="__main__":
    unittest.main()

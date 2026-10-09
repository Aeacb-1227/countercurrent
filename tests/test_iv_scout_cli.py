import unittest
from countercurrent.cli import run


class IVScoutCLITests(unittest.TestCase):
    def test_explicit_iv_and_named_rivals(self):
        result=run(["compare-ivs","cramorant","--focal-fast","PECK",
            "--opponent","altaria","--ivs","6/14/13",
            "--opponent-ivs","altaria:15/15/15","--top","2"])
        self.assertEqual(result["focal_iv_spreads_checked"],4096)
        self.assertTrue(any(tuple(x["stats"]["ivs"])==(6,14,13)
                for x in result["selected_profiles"]))
        self.assertTrue(any(x["profile"]=="explicit_opponent_iv"
                for x in result["opponent_scenarios"]))
        self.assertEqual({x["species_id"] for x in result["opponent_scenarios"]},
                         {"cramorant","altaria"})

    def test_unmatched_opponent_iv_rejected(self):
        with self.assertRaises(ValueError):
            run(["compare-ivs","cramorant",
                 "--opponent-ivs","melmetal:15/15/15"])


if __name__=="__main__":
    unittest.main()

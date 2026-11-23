import unittest

from scripts import team_order_eval_20261119 as T


class TeamOrderEvalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        T._init()
        cls.sample = T.sample600()
        cls.opponents, cls.exceptions = T.opponent_teams(T.CATALOG, cls.sample)

    def test_frozen_seed0_sample(self):
        self.assertEqual(len(self.sample), 600)
        self.assertEqual(len({s["id"] for s in self.sample}), 251)

    def test_every_draw_has_a_legal_opponent(self):
        self.assertEqual(set(self.opponents), {s["id"] for s in self.sample})
        self.assertTrue(all(len(team) == 3 for team in self.opponents.values()))
        self.assertEqual({e["species_id"] for e in self.exceptions}, {"magnezone_shadow"})

    def test_cell_reports_a_resolved_outcome(self):
        from countercurrent.experiments import team_json
        sid = self.sample[0]["id"]
        _, value = T._cell(("x", T.ORDERS["1_WK_MM_PO"], team_json(self.opponents[sid]),
                            "protect_cheap", "protect_cheap"))
        self.assertIn(value["winner"], ("a", "b", None))
        self.assertEqual(value["status"], "resolved")


if __name__ == "__main__":
    unittest.main()

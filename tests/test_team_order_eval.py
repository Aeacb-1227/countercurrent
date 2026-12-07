import unittest
from unittest.mock import patch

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
        self.assertEqual(self.exceptions, [])

    def test_cell_reports_a_resolved_outcome(self):
        from countercurrent.experiments import BATTLE_CMP_TIE, team_json
        sid = self.sample[0]["id"]
        with patch.object(T, "battle_cell", wraps=T.battle_cell) as cell:
            _, value = T._cell(("x", T.ORDERS["1_WK_MM_PO"], team_json(self.opponents[sid]),
                                "protect_cheap", "protect_cheap"))
        self.assertEqual(cell.call_args.args[6], BATTLE_CMP_TIE)
        self.assertIn(value["winner"], ("a", "b", None))
        self.assertEqual(value["status"], "resolved")


if __name__ == "__main__":
    unittest.main()


class PlannerAgainstPublicPolicyTests(unittest.TestCase):
    def test_cancel_during_counterfactual_planning(self):
        from countercurrent.experiments import battle_cell, parse_team
        from research_engine import ordinary_team_battle

        T._init()
        sample = T.sample600()[:1]
        opponents, _ = T.opponent_teams(T.CATALOG, sample)
        own = parse_team(T.CATALOG, T.ORDERS["1_WK_MM_PO"])
        planning = False
        maximize = ordinary_team_battle.maximize

        def mark_planning(*args):
            nonlocal planning
            planning = True
            return maximize(*args)

        with patch.object(ordinary_team_battle, "maximize", mark_planning):
            with self.assertRaisesRegex(InterruptedError, "completed cells remain reusable"):
                battle_cell(T.CATALOG, own, opponents[sample[0]["id"]],
                            "whole_battle", "public_counterplay", 0, "a", 900, T.CPMS,
                            ruleset=T.RULES, cancelled=lambda: planning)
        self.assertTrue(planning)

    def test_planner_runs_against_a_public_counterplay_opponent(self):
        # Regression: an opponent policy decision loop rebound the planner's
        # decision builder and raised TypeError on the next planned turn.
        from countercurrent.experiments import team_json
        T._init()
        sample = T.sample600()
        opponents, _ = T.opponent_teams(T.CATALOG, sample)
        sid = sample[0]["id"]
        _, value = T._cell(("x", T.ORDERS["1_WK_MM_PO"], team_json(opponents[sid]),
                            "whole_battle", "public_counterplay"))
        self.assertEqual(value["status"], "resolved")

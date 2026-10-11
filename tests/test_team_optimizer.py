import unittest

from countercurrent.team_optimizer import (
    ScenarioResult,
    TeamCandidate,
    evaluate_teams,
    generate_teams,
)


class TeamOptimizerTests(unittest.TestCase):
    def test_generates_orders(self):
        teams = list(generate_teams(["A", "B", "C"]))
        self.assertEqual(len(teams), 6)
        self.assertIsInstance(teams[0], TeamCandidate)

    def test_evaluates_complete_scenarios(self):
        teams = [TeamCandidate(("A", "B", "C"))]

        def evaluator(team, scenario):
            return ScenarioResult(score=scenario, uncertainty=0.1)

        result = evaluate_teams(teams, [1.0, 3.0], evaluator)
        self.assertEqual(result[0].scenarios, 2)
        self.assertEqual(result[0].score, 2.0)


if __name__ == "__main__":
    unittest.main()

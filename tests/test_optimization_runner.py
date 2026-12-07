import unittest

from countercurrent.optimization_runner import optimize_candidates
from countercurrent.team_optimizer import ScenarioResult, TeamCandidate


class OptimizationRunnerTests(unittest.TestCase):
    def test_runner_delegates_evaluation(self):
        teams = [TeamCandidate(("A", "B", "C"))]

        def evaluator(team, scenario):
            return ScenarioResult(score=1.0)

        result = optimize_candidates(teams, [object()], evaluator)
        self.assertEqual(result[0].score, 1.0)

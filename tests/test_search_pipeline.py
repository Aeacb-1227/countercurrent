import unittest

from countercurrent.search_pipeline import improve_team
from countercurrent.team_optimizer import ScenarioResult, TeamCandidate


class SearchPipelineTests(unittest.TestCase):
    def test_improves_from_seed(self):
        seed = TeamCandidate(("A", "B", "C"))

        def evaluator(team, scenario):
            return ScenarioResult(score=1.0 if "D" in team.members else 0.0)

        result, history = improve_team(
            seed,
            ["D", "E"],
            [object()],
            evaluator,
        )

        self.assertEqual(result.members.count("D"), 1)
        self.assertTrue(history)


if __name__ == "__main__":
    unittest.main()

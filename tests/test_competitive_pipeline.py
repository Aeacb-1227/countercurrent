import unittest

from countercurrent.competitive_pipeline import optimize_against_scenarios
from countercurrent.team_optimizer import TeamCandidate


class CompetitivePipelineTests(unittest.TestCase):
    def test_pipeline_requires_policy_only(self):
        class Scenario:
            identifier = "test"

            def observation_for(self, team):
                return {"team": team}

        class Result:
            score = 1.0
            uncertainty = 0.0

        teams = [TeamCandidate(("A", "B", "C"))]

        result = optimize_against_scenarios(
            teams,
            [Scenario()],
            lambda state: Result(),
        )

        self.assertEqual(result[0].score, 1.0)


if __name__ == "__main__":
    unittest.main()

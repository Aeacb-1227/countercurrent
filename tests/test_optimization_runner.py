from countercurrent.optimization_runner import optimize_candidates
from countercurrent.team_optimizer import ScenarioResult, TeamCandidate


def test_runner_delegates_evaluation():
    teams = [TeamCandidate(("A", "B", "C"))]

    def evaluator(team, scenario):
        return ScenarioResult(score=1.0)

    result = optimize_candidates(teams, [object()], evaluator)
    assert result[0].score == 1.0

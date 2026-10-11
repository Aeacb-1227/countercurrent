"""Pipeline glue for team-context competitive evaluation.

Connects team candidates to information-bounded scenarios and policies.
This module intentionally does not claim strategic truth; it provides the
composition layer required for later validated simulators and evidence models.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterable

from .opponent_scenario import OpponentScenario
from .policy_evaluator import PolicyResult
from .team_optimizer import OptimizationResult, ScenarioResult, TeamCandidate, evaluate_teams


@dataclass(frozen=True)
class EvaluationTrace:
    team: TeamCandidate
    scenario_id: str
    policy: str
    result: PolicyResult


def build_team_scorer(
    policy: Callable[[object], PolicyResult],
    *,
    name: str = "unknown_policy",
) -> Callable[[TeamCandidate, OpponentScenario], ScenarioResult]:
    """Create an optimizer-compatible scorer from an information-bounded policy.

    The policy receives a dictionary containing its submitted own team and
    the scenario's public starting information. Hidden backlines are excluded.
    """

    def score(team: TeamCandidate, scenario: OpponentScenario) -> ScenarioResult:
        state = scenario.observation_for(team)
        decision = policy(state)
        return ScenarioResult(
            score=decision.score,
            uncertainty=decision.uncertainty,
            notes=(name, scenario.identifier),
        )

    return score


def optimize_against_scenarios(
    teams: Iterable[TeamCandidate],
    scenarios: Iterable[OpponentScenario],
    policy: Callable[[object], PolicyResult],
    *,
    policy_name: str = "policy",
    top_n: int = 10,
) -> list[OptimizationResult]:
    scorer = build_team_scorer(policy, name=policy_name)
    return evaluate_teams(teams, scenarios, scorer, top_n=top_n)

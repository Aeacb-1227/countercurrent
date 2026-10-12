"""Team-context competitive optimizer primitives.

This module intentionally separates search from strategic truth. It provides a
small deterministic optimizer layer that can sit above validated simulation
engines without claiming that the current experimental simulator is a complete
GBL oracle.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations, permutations
from typing import Callable, Iterable, Sequence


@dataclass(frozen=True)
class TeamCandidate:
    """A complete three-Pokemon team submission."""

    members: tuple[str, str, str]
    order: tuple[str, str, str] | None = None
    movesets: tuple[tuple[str, ...], ...] = ()

    def identity(self) -> tuple:
        return (self.members, self.order or self.members, self.movesets)


@dataclass(frozen=True)
class ScenarioResult:
    """A scored evaluation result from an injected evaluator."""

    score: float
    uncertainty: float = 0.0
    notes: tuple[str, ...] = ()


@dataclass
class OptimizationResult:
    team: TeamCandidate
    score: float
    scenarios: int
    uncertainty: float
    breakdown: dict[str, float] = field(default_factory=dict)


def generate_teams(
    candidates: Sequence[str],
    *,
    limit: int | None = None,
) -> Iterable[TeamCandidate]:
    """Generate three-member teams.

    The caller controls legality. This deliberately does not assume roster
    ownership, rankings, or cup rules.
    """

    if limit is not None:
        if type(limit) is not int or limit < 0:
            raise ValueError("limit must be a nonnegative integer or None")
        if limit == 0:
            return
    count = 0
    for members in combinations(sorted(set(candidates)), 3):
        for order in permutations(members):
            yield TeamCandidate(members=members, order=order)
            count += 1
            if limit is not None and count >= limit:
                return


def evaluate_teams(
    teams: Iterable[TeamCandidate],
    scenarios: Iterable[object],
    evaluator: Callable[[TeamCandidate, object], ScenarioResult],
    *,
    top_n: int = 10,
) -> list[OptimizationResult]:
    """Rank teams using complete scenario evaluation.

    Hidden information must be represented by the supplied scenario. The
    evaluator is responsible for deciding what information is available.
    """

    if type(top_n) is not int or top_n < 0:
        raise ValueError("top_n must be a nonnegative integer")
    if top_n == 0:
        return []
    results: list[OptimizationResult] = []
    scenario_list = list(scenarios)

    for team in teams:
        values = [evaluator(team, scenario) for scenario in scenario_list]
        if not values:
            continue

        average = sum(v.score for v in values) / len(values)
        uncertainty = sum(v.uncertainty for v in values) / len(values)
        results.append(
            OptimizationResult(
                team=team,
                score=average,
                scenarios=len(values),
                uncertainty=uncertainty,
                breakdown={"mean_scenario_score": average},
            )
        )

    return sorted(
        results,
        key=lambda result: (result.score - result.uncertainty, result.score),
        reverse=True,
    )[:top_n]

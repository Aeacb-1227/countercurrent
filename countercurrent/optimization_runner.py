"""Integrated competitive optimization runner.

Combines candidate generation and evaluation without embedding strategic assumptions.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterable

from .team_optimizer import OptimizationResult, ScenarioResult, TeamCandidate, evaluate_teams


@dataclass(frozen=True)
class OptimizationConfig:
    top_n: int = 10


def optimize_candidates(
    candidates: Iterable[TeamCandidate],
    scenarios: Iterable[object],
    evaluator: Callable[[TeamCandidate, object], ScenarioResult],
    *,
    config: OptimizationConfig | None = None,
) -> list[OptimizationResult]:
    """Run a complete candidate evaluation pass.

    The runner intentionally delegates all battle truth to the evaluator.
    """

    config = config or OptimizationConfig()
    return evaluate_teams(
        candidates,
        scenarios,
        evaluator,
        top_n=config.top_n,
    )

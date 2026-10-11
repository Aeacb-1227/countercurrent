"""Iterative team search orchestration.

This module composes mutation generation and evaluation without assuming that
any evaluator represents perfect game truth. It is designed to sit above
validated simulation or evidence-backed evaluators.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterable

from .team_optimizer import TeamCandidate, OptimizationResult, evaluate_teams
from .team_search import generate_mutations


@dataclass(frozen=True)
class SearchIteration:
    generation: int
    candidates: int
    best_score: float | None


def improve_team(
    seed: TeamCandidate,
    replacements: Iterable[str],
    scenarios: Iterable[object],
    evaluator: Callable,
    *,
    generations: int = 1,
) -> tuple[TeamCandidate, list[SearchIteration]]:
    """Perform bounded improvement search from a seed team."""

    current = seed
    history: list[SearchIteration] = []
    replacements = tuple(replacements)
    scenarios = tuple(scenarios)

    for generation in range(generations):
        candidates = [current]
        candidates.extend(generate_mutations(current, replacements))
        results: list[OptimizationResult] = evaluate_teams(
            candidates, scenarios, evaluator, top_n=len(candidates)
        )
        if results:
            current = results[0].team
            history.append(
                SearchIteration(
                    generation=generation,
                    candidates=len(candidates),
                    best_score=results[0].score,
                )
            )

    return current, history

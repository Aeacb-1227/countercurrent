"""Benchmarking framework for comparing competitive strategies.

This module intentionally measures systems under identical scenarios. It does
not assume that any external ranking source is correct.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class BenchmarkResult:
    name: str
    wins: float
    games: int
    average_score: float
    worst_case_score: float

    @property
    def win_rate(self) -> float:
        return self.wins / self.games if self.games else 0.0


def compare_strategies(
    strategies: dict[str, Iterable[float]],
) -> list[BenchmarkResult]:
    """Compare strategy outputs on the same scenario scores.

    Higher scores represent better outcomes. Scenario generation and battle
    simulation remain external so this layer cannot accidentally create hidden
    information.
    """

    results = []
    for name, scores in strategies.items():
        values = list(scores)
        if not values:
            continue
        wins = sum(1 for value in values if value > 0)
        results.append(
            BenchmarkResult(
                name=name,
                wins=wins,
                games=len(values),
                average_score=sum(values) / len(values),
                worst_case_score=min(values),
            )
        )
    return sorted(results, key=lambda item: item.average_score, reverse=True)

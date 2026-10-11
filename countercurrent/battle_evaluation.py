"""Battle outcome primitives for competitive evaluation.

This layer intentionally models evaluation results, not the full Pokemon GO
battle engine. It provides common metrics that optimizers can consume once a
validated simulator or evidence-backed evaluator is connected.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class BattleOutcome(str, Enum):
    WIN = "win"
    LOSS = "loss"
    DRAW = "draw"


@dataclass(frozen=True)
class BattleStateScore:
    """Value of a terminal battle state."""

    outcome: BattleOutcome
    remaining_hp_fraction: float = 0.0
    remaining_energy: float = 0.0
    alignment_advantage: float = 0.0

    def validate(self) -> None:
        if not 0.0 <= self.remaining_hp_fraction <= 1.0:
            raise ValueError("HP fraction must be between zero and one")


@dataclass(frozen=True)
class BattleEvaluation:
    """Normalized evaluation result for optimizer consumption."""

    win_probability: float
    expected_score: float
    samples: int

    def validate(self) -> None:
        if not 0.0 <= self.win_probability <= 1.0:
            raise ValueError("Win probability must be between zero and one")
        if self.samples < 1:
            raise ValueError("Evaluation requires at least one sample")


def score_state(state: BattleStateScore) -> float:
    """Convert a state into a continuous optimization value."""

    state.validate()
    base = {
        BattleOutcome.WIN: 1.0,
        BattleOutcome.DRAW: 0.5,
        BattleOutcome.LOSS: 0.0,
    }[state.outcome]
    return base + 0.15 * state.remaining_hp_fraction + 0.05 * state.remaining_energy + 0.1 * state.alignment_advantage

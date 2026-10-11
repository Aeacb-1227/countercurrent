"""Opponent scenario representation for competitive team evaluation.

Scenarios describe the information available to an evaluator. They do not grant
access to hidden opponent decisions unless explicitly represented as evidence.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import FrozenSet


@dataclass(frozen=True)
class OpponentScenario:
    """A possible battle environment for evaluating a submitted team."""

    opponent_team: tuple[str, str, str]
    known_lead: str | None = None
    possible_backlines: FrozenSet[tuple[str, str]] = frozenset()
    lead_probability: float = 1.0
    source: str = "synthetic"

    def available_information(self) -> dict[str, object]:
        """Return information a player may use at battle start."""
        return {
            "known_lead": self.known_lead,
            "opponent_team_size": len(self.opponent_team),
            "source": self.source,
        }

    def validate(self) -> None:
        if len(self.opponent_team) != 3:
            raise ValueError("Opponent teams must contain exactly three Pokemon")
        if not 0.0 <= self.lead_probability <= 1.0:
            raise ValueError("Lead probability must be between zero and one")

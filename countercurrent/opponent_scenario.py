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
    identifier: str = "synthetic"

    def observation_for(self, team) -> dict[str, object]:
        """Expose the submitted own team and public starting information only."""
        self.validate()
        return {"team": team, **self.available_information()}

    def available_information(self) -> dict[str, object]:
        """Return information a player may use at battle start."""
        return {
            "known_lead": self.known_lead,
            "opponent_team_size": len(self.opponent_team),
            "source": self.source,
        }

    def validate(self) -> None:
        if type(self.identifier) is not str or not self.identifier.strip():
            raise ValueError("Scenario identifier must be nonempty text")
        if len(self.opponent_team) != 3:
            raise ValueError("Opponent teams must contain exactly three Pokemon")
        if not 0.0 <= self.lead_probability <= 1.0:
            raise ValueError("Lead probability must be between zero and one")

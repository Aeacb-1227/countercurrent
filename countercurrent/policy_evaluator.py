"""Decision policy interfaces for team-context evaluation.

Policies operate only on supplied information. A policy must not inspect hidden
opponent state unless that state is intentionally part of the observation.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable


@dataclass(frozen=True)
class BattleObservation:
    """Information available to a decision maker at a point in battle."""

    active_self: str
    active_opponent: str
    shields_self: int
    shields_opponent: int
    revealed_opponent: tuple[str, ...] = ()


@dataclass(frozen=True)
class PolicyDecision:
    action: str
    confidence: float = 0.0


@dataclass(frozen=True)
class PolicyResult:
    """Numeric research-policy evaluation, distinct from a battle action.

    This is an injected score with caller-declared uncertainty, not a
    validated battle probability or a game-facing policy decision.
    """

    score: float
    uncertainty: float = 0.0


class PolicyEvaluator:
    """Evaluate a supplied decision policy without granting oracle access."""

    def __init__(self, policy: Callable[[BattleObservation], PolicyDecision]):
        self.policy = policy

    def decide(self, observation: BattleObservation) -> PolicyDecision:
        decision = self.policy(observation)
        if not isinstance(decision, PolicyDecision):
            raise TypeError("Policies must return PolicyDecision")
        return decision

    def evaluate_observation(self, observation: BattleObservation) -> dict[str, Any]:
        decision = self.decide(observation)
        return {
            "action": decision.action,
            "confidence": decision.confidence,
            "observation": observation,
        }

"""Bounded, deterministic search over an engine's legal Fast and Charged Attacks."""

from dataclasses import dataclass
from random import Random
from typing import Generic, Hashable, TypeVar


# Per-hit shield choices make the third opposing charge a frequent window
# edge, so the 3v3 window looks four resolved charges ahead per side.
MAX_CHARGES_PER_SIDE = 4
LEVELS = ("winner", "own_resources", "opponent_resources", "ko_turn")


@dataclass(frozen=True, slots=True)
class SwitchTiming:
    """Hypothetical opponent catch timing for an ordinary team battle."""

    mode: str = "off"
    seed: int | None = None

    def __post_init__(self):
        if self.mode not in {"off", "skilled", "unskilled"}:
            raise ValueError("Expected off, skilled, or unskilled switch timing")
        if self.mode == "unskilled":
            if type(self.seed) is not int or self.seed < 0:
                raise ValueError("Unskilled switch timing requires a nonnegative integer seed")
        elif self.seed is not None:
            raise ValueError("Only unskilled switch timing uses a seed")

    def target(self, turn, available, planned_move_ready):
        if not available or self.mode == "off":
            return None
        if self.mode == "skilled":
            return available[0] if planned_move_ready else None
        # Stable per turn so a hypothetical branch can't consume the live RNG.
        return available[0] if Random(f"{self.seed}:{turn}").randrange(4) == 0 else None


@dataclass(frozen=True, slots=True)
class ChargeReplay:
    """A fixed reference lead policy through the recorded final turn."""

    through_turn: int
    charges: tuple[tuple[int, str], ...]

    def move_at(self, turn):
        return next((move_id for t, move_id in self.charges if turn == t), None)


@dataclass(frozen=True, slots=True)
class ShieldReplay:
    """A side's recorded shield uses through the recorded final turn.

    Through that turn the side shields a Charged Attack only on a listed turn.
    """

    through_turn: int
    turns: frozenset[int]


@dataclass(frozen=True, slots=True)
class Resources:
    hp: int
    energy: int
    shields: int
    switch_clock: int = 0


@dataclass(frozen=True, slots=True)
class Outcome:
    """Whole-battle result from the planning side's perspective."""

    winner: str | None
    player: str
    resolved: bool
    own: Resources
    opponent: Resources
    opponent_starting_shields: int
    turns: int
    matchup_ko_turn: int | None = None

    def levels(self):
        # Only a resolved double faint is a tie. Incomplete rollouts rank
        # below resolved outcomes and retain their recorded resources.
        result = (2 if self.winner == self.player else 1 if self.winner is None else 0)
        return (
            result if self.resolved else -1,
            (self.own.hp, self.own.energy, self.own.shields,
             self.opponent_starting_shields - self.opponent.shields,
             self.opponent.switch_clock - self.own.switch_clock),
            (-self.opponent.hp, -self.opponent.energy, -self.opponent.shields),
            -self.turns,
        )

    def deciding_level(self, other):
        return next((name for name, left, right in zip(LEVELS, self.levels(), other.levels())
                     if left != right), None)


Action = TypeVar("Action")


@dataclass(frozen=True, slots=True)
class Decision(Generic[Action]):
    state: Hashable
    actions: tuple[Action, ...]


@dataclass(frozen=True, slots=True)
class Plan(Generic[Action]):
    action: Action
    outcome: Outcome


def maximize(root, advance, cache):
    """Explore all legal branches until the engine returns a fixed rollout.

    The adapter compresses forced turns and ends the search at a matchup
    boundary or at four resolved charges for either side. A fresh search may
    reuse a suffix only if the state and remaining horizon are identical.
    """
    # Iterative depth first search also supports long chains of Fast Attacks
    # at capped energy without consuming Python's recursion limit.
    if root.state in cache:
        return cache[root.state]
    exhausted = object()
    stack = [(root, iter(root.actions), None, None)]
    while stack:
        decision, actions, best, incoming = stack[-1]
        action = next(actions, exhausted)
        if action is exhausted:
            cache[decision.state] = best
            stack.pop()
            if not stack:
                return best
            parent, parent_actions, parent_best, parent_incoming = stack[-1]
            if parent_best is None or _objective(best.outcome) > _objective(parent_best.outcome):
                stack[-1] = (parent, parent_actions, Plan(incoming, best.outcome), parent_incoming)
            continue
        after = advance(decision.state, action)
        if isinstance(after, Decision):
            if after.state not in cache:
                stack.append((after, iter(after.actions), None, action))
                continue
            outcome = cache[after.state].outcome
        else:
            outcome = after
        if best is None or _objective(outcome) > _objective(best.outcome):
            stack[-1] = (decision, actions, Plan(action, outcome), incoming)


def _objective(outcome):
    return outcome.levels()

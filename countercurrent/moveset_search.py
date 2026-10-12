"""Search primitives for alternate move configurations.

Moveset choice is intentionally separated from species ranking. A later
validated evaluator decides whether a move change is actually beneficial.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class MovesetMutation:
    species: str
    slot: int
    replacement_move: str


def generate_moveset_mutations(
    species: str,
    current_moves: tuple[str, ...],
    alternatives: Iterable[str],
) -> Iterable[MovesetMutation]:
    choices = sorted(set(alternatives))
    for slot in range(len(current_moves)):
        for move in choices:
            if move != current_moves[slot]:
                yield MovesetMutation(species, slot, move)


def apply_moveset_mutation(
    moves: tuple[str, ...], mutation: MovesetMutation
) -> tuple[str, ...]:
    updated = list(moves)
    updated[mutation.slot] = mutation.replacement_move
    return tuple(updated)

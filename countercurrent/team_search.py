"""Search primitives for exploring team construction choices."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import combinations
from typing import Iterable


@dataclass(frozen=True)
class TeamMutation:
    """A possible change from a current team."""

    replacement_slot: int
    replacement: str


def generate_replacements(team: tuple[str, str, str], pool: Iterable[str]) -> Iterable[TeamMutation]:
    """Generate single-slot substitutions.

    This intentionally does not decide legality, ownership, or strategic value.
    Those remain external evidence-driven concerns.
    """

    for slot in range(3):
        for candidate in sorted(set(pool)):
            if candidate not in team:
                yield TeamMutation(slot, candidate)


def apply_mutation(team: tuple[str, str, str], mutation: TeamMutation) -> tuple[str, str, str]:
    members = list(team)
    members[mutation.replacement_slot] = mutation.replacement
    return tuple(members)

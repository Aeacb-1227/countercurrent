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

    candidates = sorted(set(pool))
    for slot in range(3):
        for candidate in candidates:
            if candidate not in team:
                yield TeamMutation(slot, candidate)


def apply_mutation(team: tuple[str, str, str], mutation: TeamMutation) -> tuple[str, str, str]:
    members = list(team)
    members[mutation.replacement_slot] = mutation.replacement
    return tuple(members)


def generate_mutations(team: "TeamCandidate", pool: Iterable[str]) -> Iterable["TeamCandidate"]:
    """Adapt pure member substitutions to optimizer candidates.

    Full moveset replacement requires a separate legal move assignment. Do
    not silently copy an old species' attack slots to its replacement.
    """
    from .team_optimizer import TeamCandidate

    if team.movesets:
        raise ValueError("Replacing an exact-moveset member requires new explicit legal moves")
    for mutation in generate_replacements(team.members, pool):
        outgoing = team.members[mutation.replacement_slot]
        new_members = apply_mutation(team.members, mutation)
        new_order = (tuple(mutation.replacement if member == outgoing else member
                           for member in team.order)
                     if team.order is not None else None)
        yield TeamCandidate(members=new_members, order=new_order)

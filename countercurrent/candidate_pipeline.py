"""Unified candidate generation for competitive team search.

Combines species, moveset, and order exploration primitives without assigning
strategic truth. Evaluation remains external.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product
from typing import Iterable

from .team_optimizer import TeamCandidate


@dataclass(frozen=True)
class BuildSpace:
    species: tuple[str, ...]
    movesets: tuple[tuple[tuple[str, ...], ...], ...] = ()


def generate_candidate_teams(space: BuildSpace, limit: int | None = None) -> Iterable[TeamCandidate]:
    """Generate complete candidate submissions from a declared search space."""

    count = 0
    seen: set[tuple] = set()

    for members in product(space.species, repeat=3):
        if len(set(members)) != 3:
            continue

        for order in ((members[0], members[1], members[2]),
                      (members[0], members[2], members[1]),
                      (members[1], members[0], members[2]),
                      (members[1], members[2], members[0]),
                      (members[2], members[0], members[1]),
                      (members[2], members[1], members[0])):
            candidate = TeamCandidate(members=tuple(sorted(members)), order=order)
            if candidate.identity() in seen:
                continue
            seen.add(candidate.identity())
            yield candidate
            count += 1
            if limit is not None and count >= limit:
                return

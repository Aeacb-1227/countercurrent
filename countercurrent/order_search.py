"""Search primitives for lead and team ordering choices."""

from __future__ import annotations

from collections import Counter
from itertools import permutations
from typing import Iterable


def generate_orders(team: tuple[str, str, str]) -> Iterable[tuple[str, str, str]]:
    """Generate possible battlefield orders for a complete team."""

    yield from permutations(team)


def reorder_team(
    team: tuple[str, str, str],
    order: tuple[str, str, str],
) -> tuple[str, str, str]:
    """Return a validated order containing the same members."""

    if len(team) != 3 or len(order) != 3 or Counter(team) != Counter(order):
        raise ValueError("order must contain exactly the same three members")
    return order

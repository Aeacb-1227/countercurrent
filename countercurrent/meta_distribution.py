"""Weighted opponent distributions for competitive evaluation."""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class MetaEntry:
    opponent: object
    weight: float
    source: str = "unknown"


@dataclass
class MetaDistribution:
    entries: tuple[MetaEntry, ...]

    def normalized(self) -> tuple[MetaEntry, ...]:
        if any(type(entry.weight) not in (int, float) or not isfinite(entry.weight) or entry.weight < 0
               for entry in self.entries):
            raise ValueError("Meta distribution weights must be finite nonnegative numbers")
        largest = max((entry.weight for entry in self.entries), default=0.0)
        total = sum(entry.weight / largest for entry in self.entries) if largest else 0.0
        if total == 0:
            return tuple(
                MetaEntry(entry.opponent, 0.0, entry.source)
                for entry in self.entries
            )
        return tuple(
            MetaEntry(entry.opponent, (entry.weight / largest) / total, entry.source)
            for entry in self.entries
        )

"""Weighted opponent distributions for competitive evaluation."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class MetaEntry:
    opponent: object
    weight: float
    source: str = "unknown"


@dataclass
class MetaDistribution:
    entries: tuple[MetaEntry, ...]

    def normalized(self) -> tuple[MetaEntry, ...]:
        total = sum(max(0.0, entry.weight) for entry in self.entries)
        if total == 0:
            return tuple(
                MetaEntry(entry.opponent, 0.0, entry.source)
                for entry in self.entries
            )
        return tuple(
            MetaEntry(entry.opponent, entry.weight / total, entry.source)
            for entry in self.entries
        )

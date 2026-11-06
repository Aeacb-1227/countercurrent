"""Explicit real-elapsed-time assumptions for the 2026 GBL switch cooldown.

PvP action resolution advances in half-second turns, while the 45-second switch
cooldown continues through the real-time Charged Attack sequence. Official
sources do NOT publish a universal duration for those sequences. Therefore the
research engine only considers extra animation time when a caller explicitly
supplies a versioned/sourced or clearly hypothetical duration. No default
charged-animation timing is manufactured.

This is a conditional sensitivity model, not game parity certification.
"""
from __future__ import annotations

from dataclasses import dataclass

PVP_TURN_MS = 500
SWITCH_COOLDOWN_MS = 45_000


def _nonnegative_milliseconds(value: int, name: str) -> int:
    if type(value) is not int or value < 0:
        raise ValueError(f"{name} must be a nonnegative integer number of milliseconds")
    return value


def projected_switch_turns(remaining_ms: int) -> int:
    """A UI/backwards-compatible projection, not the authoritative clock."""
    _nonnegative_milliseconds(remaining_ms, "remaining_ms")
    return (remaining_ms + PVP_TURN_MS - 1) // PVP_TURN_MS


def advance_switch_clock(remaining_ms: int, elapsed_ms: int) -> int:
    _nonnegative_milliseconds(remaining_ms, "remaining_ms")
    _nonnegative_milliseconds(elapsed_ms, "elapsed_ms")
    return max(0, remaining_ms - elapsed_ms)


@dataclass(frozen=True)
class ElapsedClockModel:
    """Explicit extra elapsed time per *resolved* Charged Attack.

    Every action turn already contributes 500 ms. `extra_ms_per_charge` is
    additional real time spent on its full sequence (including any shield UI)
    *beyond* that action turn, not the total wall duration. Two actually
    resolved CMP Charged Attacks receive two increments; a cancelled second
    attack does not. This is a modeled assumption until replay-validated.

    `evidence_basis` is descriptive and cannot promote any battle to a
    validated real-world prediction.
    """
    extra_ms_per_charge: int
    evidence_basis: str = "synthetic_sensitivity"
    source_id: str | None = None

    def __post_init__(self):
        _nonnegative_milliseconds(self.extra_ms_per_charge, "extra_ms_per_charge")
        if self.extra_ms_per_charge > 120_000:
            raise ValueError("extra_ms_per_charge exceeds supported bounded research range")
        if self.evidence_basis not in ("synthetic_sensitivity", "timestamped_trace_pending_review"):
            raise ValueError("Unsupported real-time evidence basis")
        if (self.source_id is not None and
                (type(self.source_id) is not str or not self.source_id.strip())):
            raise ValueError("source_id must be nonempty if provided")
        if self.evidence_basis == "timestamped_trace_pending_review" and self.source_id is None:
            raise ValueError("Trace-based duration requires a source_id")

    def elapsed_ms(self, resolved_charges: int = 0) -> int:
        if type(resolved_charges) is not int or resolved_charges < 0 or resolved_charges > 2:
            raise ValueError("Expected 0..2 resolved Charged Attacks in one PvP turn")
        return PVP_TURN_MS + resolved_charges * self.extra_ms_per_charge

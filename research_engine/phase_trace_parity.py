"""Deterministic per-phase state snapshots and strict external replay comparator.

Pure comparison infrastructure. Even a perfect comparison of two simulators,
or of synthetic snapshots, is NOT independent 2026 Pokémon GO game parity.
No automatic upload, model ranking, learning or unverified eyewitness labeling.
"""
from __future__ import annotations

from dataclasses import asdict, is_dataclass
from math import isfinite
from typing import Any


PHASES = frozenset({
    "ready", "after_catch", "after_charged", "after_fast_resolution",
    "after_tick", "after_post_charge_swap", "after_voluntary_swaps",
})
SOURCES = frozenset({"synthetic", "external_simulator", "human_gbl_recording"})


def capture_phase(phase: str, a, b, turn: int) -> dict:
    """Capture *all three slots* and current switch/energy/turn state.

    This can be called directly as the new run_battle phase_observer callback.
    SideState is duck-typed deliberately, permitting a separately derived
    reference trace to share the serialized schema without simulator internals.
    """
    if phase not in PHASES or type(turn) is not int or turn < 0:
        raise ValueError("Invalid phase or nonnegative integer turn")

    def side(s):
        members = []
        for member in s.members:
            c = member.combatant
            special = member.special_state
            if special is not None and not is_dataclass(special):
                raise ValueError("Unsupported special-state serializer")
            members.append({
                "species_id": c.species_id, "types": list(c.types),
                "attack": c.attack, "defense": c.defense,
                "hp": c.hp, "max_hp": c.max_hp, "energy": c.energy,
                "attack_stage": c.attack_stage,
                "defense_stage": c.defense_stage,
                "shadow": c.shadow,
                "fast_move_id": member.fast.move_id,
                "charged_move_ids": [move.move_id for move in member.charged],
                "special_state_type": type(special).__name__ if special is not None else None,
                "special_state": asdict(special) if special is not None else None,
            })
        return {
            "active": s.active, "shields": s.shields,
            "switch_clock": s.switch_clock,
            "pending_fast": s.pending_fast,
            "swaps_used": s.swaps_used, "members": members,
        }
    return {"phase": phase, "turn": turn, "a": side(a), "b": side(b)}


def _first_difference(left: Any, right: Any, path: str,
                      *, float_tolerance: float) -> str | None:
    """Return a precise mismatched path. Types matter: True is not 1."""
    if type(left) is not type(right):
        return path + ":type"
    if type(left) is dict:
        if set(left) != set(right):
            return path + ":keys"
        for name in sorted(left):
            diff = _first_difference(left[name], right[name], path + "." + name,
                                     float_tolerance=float_tolerance)
            if diff:
                return diff
        return None
    if type(left) is list:
        if len(left) != len(right):
            return path + ":length"
        for index, (l, r) in enumerate(zip(left, right)):
            diff = _first_difference(l, r, path + "[" + str(index) + "]",
                                     float_tolerance=float_tolerance)
            if diff:
                return diff
        return None
    if type(left) is float:
        if not isfinite(left) or not isfinite(right):
            return path + ":nonfinite"
        return None if abs(left - right) <= float_tolerance else path
    return None if left == right else path


def compare_phase_traces(expected: list[dict], actual: list[dict], *,
                         source_kind: str, source_reference: str,
                         float_tolerance: float = 1e-6,
                         max_discrepancies: int = 25) -> dict:
    """Compare full state and phase/turn order, never only the final winner.

    A human recording source_kind is a *user-supplied provenance label*, not
    evidence that a reviewer independently extracted or certified the trace.
    """
    if source_kind not in SOURCES or type(source_reference) is not str or not source_reference.strip():
        raise ValueError("Explicit independent/synthetic provenance required")
    if type(expected) is not list or type(actual) is not list:
        raise ValueError("Expected and actual snapshot arrays required")
    if (type(float_tolerance) is not float or not isfinite(float_tolerance) or
            not 0 <= float_tolerance <= 1e-3 or
            type(max_discrepancies) is not int or
            not 1 <= max_discrepancies <= 1000):
        raise ValueError("Invalid comparison tolerance/limit")
    if not expected or not actual:
        raise ValueError("Refuse to report parity on an empty trace")
    discrepancies = []
    for i in range(max(len(expected), len(actual))):
        if i >= len(expected) or i >= len(actual):
            discrepancies.append({"index": i, "path": "trace[" + str(i) + "]:missing_checkpoint"})
        else:
            e, a = expected[i], actual[i]
            if type(e) is not dict or type(a) is not dict:
                raise ValueError("Each checkpoint must be a JSON-compatible object")
            diff = _first_difference(e, a, "trace[" + str(i) + "]",
                                     float_tolerance=float_tolerance)
            if diff is not None:
                discrepancies.append({"index": i, "path": diff})
        if len(discrepancies) >= max_discrepancies:
            break
    return {
        "source_kind_unverified": source_kind,
        "source_reference_unverified": source_reference,
        "expected_checkpoints": len(expected),
        "actual_checkpoints": len(actual),
        "matched_all_provided_checkpoints": not discrepancies,
        "discrepancies": discrepancies,
        "truncated_discrepancy_report": len(discrepancies) >= max_discrepancies,
        "independently_certified_2026_game_parity": False,
        "eligible_for_strategic_ranking": False,
        "note": ("Synthetic tests and external simulator agreement cannot establish live game parity. "
                 "Real dated footage, independently reviewed frame/state extraction, "
                 "full-team cases and negative controls are still required."),
    }

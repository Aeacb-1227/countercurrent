"""Finite, labeled alternative initial states for recorded 3v3 replay.

The video cannot reveal an opponent's exact IVs, initial energy or bench HP.
This module preserves explicitly supplied alternatives as *hypotheses*, runs
the SAME recorded player actions in each branch, and compares only reviewed
visible/derived evidence. It never substitutes a default PvPoke build or
converts a share of matching hypotheses into an Elo/win probability.

The branch set is caller-selected and explicitly NON-exhaustive.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from hashlib import sha256
from itertools import product
import json
from math import prod

if __package__:
    from .battle_state_core import Combatant, SpecialMechanicRequired
else:
    from battle_state_core import Combatant, SpecialMechanicRequired
if __package__:
    from .ordinary_team_battle import SideState
else:
    from ordinary_team_battle import SideState
if __package__:
    from .recorded_action_replay import TurnFrame, run_recorded_actions
else:
    from recorded_action_replay import TurnFrame, run_recorded_actions
if __package__:
    from .phase_trace_parity import capture_phase
else:
    from phase_trace_parity import capture_phase
if __package__:
    from .observational_parity import compare_video_observations, validate_evidence
else:
    from observational_parity import compare_video_observations, validate_evidence


BASES = frozenset({
    "explicit_iv_level_claim", "manual_frame_constraint",
    "reviewed_count_estimate", "unverified_scenario", "synthetic_test",
})
MAX_AXES = 6
MAX_CHOICES_PER_AXIS = 16
MAX_BRANCHES = 128


@dataclass(frozen=True)
class InitialOption:
    """An explicit, *correlated* candidate for one whole Pokémon state."""
    label: str
    combatant: Combatant
    basis: str
    evidence_ref: str

    def __post_init__(self):
        if (type(self.label) is not str or not self.label.strip()
                or len(self.label) > 120 or
                not isinstance(self.combatant, Combatant)
                or self.basis not in BASES or
                type(self.evidence_ref) is not str or
                not self.evidence_ref.strip() or len(self.evidence_ref) > 1024):
            raise ValueError("Every option needs a labeled, sourced complete Combatant")


@dataclass(frozen=True)
class MemberAxis:
    side: str
    slot: int
    options: tuple[InitialOption, ...]

    def __post_init__(self):
        if (self.side not in ("a", "b")
                or type(self.slot) is not int or self.slot not in (0, 1, 2)
                or type(self.options) is not tuple
                or not 1 <= len(self.options) <= MAX_CHOICES_PER_AXIS
                or any(not isinstance(o, InitialOption) for o in self.options)
                or len({o.label for o in self.options}) != len(self.options)):
            raise ValueError("Invalid initial-state choice axis")


def iv_level_option(
    catalog, cpms, template: Combatant, *,
    label: str, ivs: tuple[int, int, int], level: float, energy: int,
    hp_remaining: int, cp_cap: int, evidence_ref: str,
) -> InitialOption:
    """Compute a candidate without assigning an unobserved 'typical' IV.

    This applies a caller-identified *exact* IV and level hypothesis.
    Attack, Defense and maximum HP travel together so impossible independent
    stat products cannot arise from a cartesian product of scalar ranges.
    """
    try:
        from countercurrent.catalog import battle_stats, check_ivs
    except ModuleNotFoundError as exc:
        if exc.name != "countercurrent":
            raise
        # Research tests and command-line tools can run with research_engine
        # as the working directory, without the repository root in sys.path.
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from countercurrent.catalog import battle_stats, check_ivs
    if type(template) is not Combatant:
        raise ValueError("Exact source Combatant template required")
    check_ivs(ivs)
    if type(cp_cap) is not int or cp_cap < 10 or type(energy) is not int or not 0 <= energy <= 100:
        raise ValueError("Explicit CP cap and 0..100 starting energy required")
    if type(hp_remaining) is not int or hp_remaining < 1:
        raise ValueError("Specify positive remaining HP, never assume full health")
    if template.species_id not in catalog.species:
        raise ValueError("Species/form missing from pinned source catalog")
    source = catalog.species[template.species_id]
    source_types = tuple(x for x in source["types"] if x != "none")
    combat_types = tuple(x for x in template.types if x != "none")
    if source_types != combat_types:
        raise ValueError("Template types disagree with pinned species form")
    if (type(level) not in (int, float) or
            float(level) < float(source.get("levelFloor", 1))):
        raise ValueError("Hypothesized numeric level below source floor")
    stats = battle_stats(source, ivs, level, cpms)
    if stats.cp > cp_cap or hp_remaining > stats.hp:
        raise ValueError("Hypothesis violates CP cap or recorded remaining HP")
    updated = replace(
        template, attack=stats.attack, defense=stats.defense,
        hp=hp_remaining, max_hp=stats.hp, energy=energy,
    )
    return InitialOption(
        label=label, combatant=updated,
        basis="explicit_iv_level_claim", evidence_ref=evidence_ref,
    )


def _candidate_start(base_a: SideState, base_b: SideState,
                     axes: tuple[MemberAxis, ...],
                     options: tuple[InitialOption, ...]) -> tuple[SideState, SideState]:
    sides = {"a": base_a, "b": base_b}
    for axis, opt in zip(axes, options):
        side = sides[axis.side]
        before = side.members[axis.slot].combatant
        candidate = opt.combatant
        if (before.species_id != candidate.species_id or
                before.types != candidate.types or
                before.shadow != candidate.shadow):
            raise ValueError("Hypothesis silently changed the selected Pokémon/form")
        members = list(side.members)
        members[axis.slot] = replace(members[axis.slot], combatant=candidate)
        sides[axis.side] = replace(side, members=tuple(members))
    return sides["a"], sides["b"]


def run_initial_state_ensemble(
    a: SideState, b: SideState,
    frames: tuple[TurnFrame, ...],
    evidence: dict,
    axes: tuple[MemberAxis, ...],
    *, chance_seed: int | None = None,
    max_branches: int = MAX_BRANCHES,
) -> dict:
    """Test finite start-state possibilities without selecting a 'winning IV'.

    'match' means ONLY all submitted video observations match this one
    experimental trace. Illegal schedules in a branch remain errors rather
    than being discarded in favor of convenient surviving hypotheses.
    """
    validate_evidence(evidence)
    if not isinstance(a, SideState) or not isinstance(b, SideState):
        raise ValueError("Two explicit full starting team states required")
    if (type(axes) is not tuple or not 1 <= len(axes) <= MAX_AXES
            or any(not isinstance(axis, MemberAxis) for axis in axes)):
        raise ValueError("1..6 explicit initial-state axes required")
    indices = [(axis.side, axis.slot) for axis in axes]
    if len(set(indices)) != len(indices):
        raise ValueError("Each team member may have only one correlated state axis")
    if type(max_branches) is not int or not 1 <= max_branches <= MAX_BRANCHES:
        raise ValueError("Branch bound must be 1..128")
    total = prod(len(axis.options) for axis in axes)
    if total > max_branches:
        raise ValueError("Explicit branch count exceeds safety budget; narrow possibilities")
    if type(chance_seed) not in (int, type(None)):
        raise ValueError("Chance seed must be exact integer or absent")
    if type(frames) is not tuple or not frames:
        raise ValueError("Explicit turn script required")
    # All potential branches must preserve the same static equipped moves.
    for axis in axes:
        template = (a if axis.side == "a" else b).members[axis.slot].combatant
        for opt in axis.options:
            if (opt.combatant.species_id != template.species_id
                    or opt.combatant.types != template.types
                    or opt.combatant.shadow != template.shadow):
                raise ValueError("Cannot replace species, typing or Shadow state in an IV axis")
    reports = []
    matched, contradicted, errors = 0, 0, 0
    for n, options in enumerate(product(*(axis.options for axis in axes))):
        ids = [
            {"side": axis.side, "slot": axis.slot,
             "option": opt.label, "basis_user_declared": opt.basis,
             "evidence_ref_unverified": opt.evidence_ref}
            for axis, opt in zip(axes, options)
        ]
        aa, bb = _candidate_start(a, b, axes, options)
        # Hash the COMPLETE six-member state, including unchanged team slots
        # and equipped moves. The digest is only a reproducibility key:
        # it neither authenticates any source nor leaks raw opponent IVs.
        initial_state = capture_phase("ready", aa, bb, 0)
        members_fingerprint = sha256(json.dumps(
            initial_state, sort_keys=True, separators=(",", ":"),
        ).encode("utf-8")).hexdigest()
        trace = []
        actual_move_uses = {}
        try:
            record = run_recorded_actions(
                aa, bb, frames, chance_seed=chance_seed,
                phase_observer=lambda phase, sa, sb, turn:
                    trace.append(capture_phase(phase, sa, sb, turn)),
                action_observer=lambda index, side, kind, move_id:
                    actual_move_uses.__setitem__((index, side, kind), move_id),
            )
            comparison = compare_video_observations(
                evidence, trace, action_uses=actual_move_uses)
        except (ValueError, SpecialMechanicRequired) as exc:
            errors += 1
            reports.append({
                "branch_number": n, "assumptions": ids,
                "initial_state_digest_sha256": members_fingerprint,
                "result": "replay_execution_error_not_evidence_contradiction",
                "error_type": type(exc).__name__,
                "error_message": str(exc)[:400],
                "eligible_for_strategic_ranking": False,
            })
            continue
        if comparison["all_provided_observations_match"]:
            matched += 1
            tag = "consistent_with_provided_observations_only"
        else:
            contradicted += 1
            tag = "contradicts_one_or_more_provided_observations"
        reports.append({
            "branch_number": n, "assumptions": ids,
            "initial_state_digest_sha256": members_fingerprint,
            "result": tag,
            "trace_length": len(trace),
            "observations_matched": comparison["observations_matched"],
            "observations_failed": comparison["observations_failed"],
            "discrepancies": comparison["discrepancies"],
            "script_reason": record.reason,
            "scripted_winner_not_verified": record.winner,
            "eligible_for_strategic_ranking": False,
        })
    result = (
        "unevaluable_all_branches_failed" if errors == total else
        "all_evaluable_branches_consistent" if matched and not contradicted
        and not errors else
        "none_consistent_with_evidence" if contradicted == total else
        "mixed_or_partially_unevaluable"
    )
    return {
        "status": "bounded_hypothetical_start_state_replay_not_game_parity",
        "evidence_case_id": evidence["case_id"],
        "source_kind_unverified": evidence["source"]["kind"],
        "total_caller_supplied_hypotheses": total,
        "matched_hypotheses": matched,
        "contradicted_hypotheses": contradicted,
        "simulation_error_hypotheses": errors,
        "classification": result,
        "branches": reports,
        "hypotheses_exhaust_all_real_opponent_ivs_levels_energy": False,
        "actual_hidden_ivs_independently_verified": False,
        "match_fraction_is_a_win_probability": False,
        "own_collection_or_past_records_loaded": False,
        "independently_certified_real_game_parity": False,
        "eligible_for_strategic_ranking": False,
        "warning": (
            "Only caller-selected initial state hypotheses were tested; no "
            "distribution or completeness over real hidden IVs/energy is implied. "
            "Matching public observations cannot certify the private game state "
            "or a correct 2026 battle engine."
        ),
    }


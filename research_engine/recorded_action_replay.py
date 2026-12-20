"""Replay an explicitly supplied turn-by-turn 3v3 action schedule.

This is a deterministic *experimental mechanics* bridge for reviewed footage,
NOT a player-choice predictor. All actions, shield decisions, charged-move IDs,
forced targets, and post-charge swaps are supplied, never hallucinated from a
policy. If a needed action is missing or illegal, stop rather than guessing.

The imported ordinary battle rules remain unverified against full 2026 GBL.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from random import Random
from typing import Callable

if __package__:
    from .battle_state_core import cmp_order, SpecialMechanicRequired
else:
    from battle_state_core import cmp_order, SpecialMechanicRequired
if __package__:
    from .ordinary_team_battle import (
        SideState, BattleRecord, _charge, _fast, _fast_completions
    )
else:
    from ordinary_team_battle import (
        SideState, BattleRecord, _charge, _fast, _fast_completions
    )
if __package__:
    from .scenario_policy_battery import Policy
else:
    from scenario_policy_battery import Policy

_BASE = Policy("preserve", "cheap", "throw_ready", "stay", False, "a")
MODES = frozenset({"fast", "charge", "swap", "continue", "wait"})


@dataclass(frozen=True)
class TurnAction:
    mode: str
    move_id: str | None = None
    target: int | None = None
    shield: bool | None = None
    post_charge_target: int | None = None
    undercharge: bool = False
    charge_multiplier: float | None = None

    def __post_init__(self):
        if self.mode not in MODES:
            raise ValueError("Unknown recorded action mode")
        if type(self.undercharge) is not bool:
            raise ValueError("Undercharge must be explicitly boolean")
        if self.mode == "charge":
            if type(self.move_id) is not str or not self.move_id:
                raise ValueError("Charge actions need an exact move ID")
            if self.charge_multiplier is not None and (
                    type(self.charge_multiplier) not in (int, float) or
                    not .25 <= self.charge_multiplier <= 1):
                raise ValueError("Charge multiplier must be a number in [0.25, 1]")
            if self.undercharge and self.charge_multiplier is None:
                raise SpecialMechanicRequired(
                    "Exact undercharge damage strength is not replay-verified")
            if self.undercharge and self.charge_multiplier == 1:
                raise ValueError("A full charge contradicts an explicit undercharge")
        elif self.move_id is not None or self.undercharge or self.charge_multiplier is not None:
            raise ValueError("Non-charge action cannot contain a move or charge strength")
        if self.mode == "swap":
            if type(self.target) is not int or self.target not in (0, 1, 2):
                raise ValueError("Swap action needs target team index")
        elif self.target is not None:
            raise ValueError("Swap target is only valid for swap actions")
        if self.shield is not None and type(self.shield) is not bool:
            raise ValueError("Shield decision must be boolean or unknown")
        if (self.post_charge_target is not None and
                (type(self.post_charge_target) is not int or
                 self.post_charge_target not in (0, 1, 2))):
            raise ValueError("Invalid post-charge team target")


@dataclass(frozen=True)
class TurnFrame:
    turn: int
    a: TurnAction
    b: TurnAction
    cmp_tie_winner: str | None = None
    forced_a_target: int | None = None
    forced_b_target: int | None = None

    def __post_init__(self):
        if (type(self.turn) is not int or self.turn < 0 or
                not isinstance(self.a, TurnAction) or
                not isinstance(self.b, TurnAction) or
                self.cmp_tie_winner not in (None, "a", "b")):
            raise ValueError("Invalid recorded turn frame")
        for idx in (self.forced_a_target, self.forced_b_target):
            if idx is not None and (type(idx) is not int or idx not in (0, 1, 2)):
                raise ValueError("Invalid forced-replacement target")


def _forced_recorded(side: SideState, chosen: int | None) -> SideState:
    if side.current.combatant.hp > 0:
        if chosen is not None:
            raise ValueError("Forced replacement provided when active is alive")
        return side
    options = [i for i in side.remaining if i != side.active]
    if not options:
        if chosen is not None:
            raise ValueError("Cannot replace eliminated full team")
        return side
    if chosen is None:
        raise ValueError("Missing recorded forced-replacement choice")
    if chosen not in options:
        raise ValueError("Illegal recorded forced-replacement choice")
    return side.swap(chosen, forced=True)


def _chosen_charge(side: SideState, act: TurnAction):
    if side.current.combatant.hp <= 0:
        raise ValueError("Fainted Pokémon cannot act")
    if side.pending_fast:
        if act.mode != "continue" or act.post_charge_target is not None:
            raise ValueError("Fast Attack pending; only explicit continue is legal")
        return None
    if act.mode == "continue":
        raise ValueError("Cannot continue without a pending Fast Attack")
    if act.mode == "charge":
        moves = [m for m in side.current.charged if m.move_id == act.move_id]
        if not moves:
            raise ValueError("Requested charged move is not equipped")
        if side.current.combatant.energy < moves[0].energy_cost:
            raise ValueError("Requested charged move lacks energy")
        return moves[0]
    return None


def _response_policy(defender: SideState, act: TurnAction) -> Policy:
    if defender.shields > 0 and act.shield is None:
        raise ValueError("Unknown shield response; cannot invent choice")
    if defender.shields == 0 and act.shield is True:
        raise ValueError("Cannot shield at zero shields")
    return replace(_BASE, shield="protect" if act.shield is True else "preserve")


def _post_swap(side: SideState, target: int | None) -> SideState:
    if target is None:
        return side
    if side.current.combatant.hp <= 0 or side.pending_fast or side.switch_clock:
        raise ValueError("Recorded post-charge swap is not legal in experimental model")
    if target == side.active or target not in side.remaining:
        raise ValueError("Recorded post-charge destination unavailable")
    return side.swap(target)


def run_recorded_actions(
    a: SideState,
    b: SideState,
    frames: tuple[TurnFrame, ...],
    *,
    chance_seed: int | None = None,
    phase_observer: Callable[[str, SideState, SideState, int], None] | None = None,
    action_observer: Callable[[int, str, str, str], None] | None = None,
) -> BattleRecord:
    """Run only recorded actions; unknown future turns end as incomplete.

    Explicit action schedules are known *after* the battle and cannot be
    used as human action policy predictions. Full-game parity stays unproven.
    """
    if type(frames) is not tuple or not 1 <= len(frames) <= 2000:
        raise ValueError("Provide 1..2000 explicit turn frames")
    if any(not isinstance(frame, TurnFrame) or frame.turn != i
           for i, frame in enumerate(frames)):
        raise ValueError("Action frames must cover every turn from zero in order")
    if chance_seed is not None and type(chance_seed) is not int:
        raise ValueError("Chance seed must be an integer or absent")
    rng = Random(chance_seed) if chance_seed is not None else None
    events = []
    elapsed = 0
    after_charge = False
    emitted_checkpoints = 0

    def emit(phase):
        nonlocal emitted_checkpoints
        if phase_observer is not None:
            phase_observer(phase, a, b, elapsed)
        emitted_checkpoints += 1

    for frame in frames:
        if not a.remaining or not b.remaining:
            raise ValueError("Replay supplied more action frames after terminal KO")
        a = _forced_recorded(a, frame.forced_a_target)
        b = _forced_recorded(b, frame.forced_b_target)
        emit("ready")
        if after_charge and any(action.mode in {"fast", "charge"} for action in (frame.a, frame.b)):
            raise ValueError("Fresh attacks are blocked on the post-charge action turn")
        ca = _chosen_charge(a, frame.a)
        cb = _chosen_charge(b, frame.b)
        if frame.a.mode == "swap":
            a = a.swap(frame.a.target)
            events.append(f"a:recorded_swap:{frame.a.target}:turn={elapsed}")
        if frame.b.mode == "swap":
            b = b.swap(frame.b.target)
            events.append(f"b:recorded_swap:{frame.b.target}:turn={elapsed}")
        emit("after_voluntary_swaps")

        # Fast Attacks begin on their declared turn and may finish during
        # the other trainer's Charged Attack. Capture the actual selected
        # start, not merely a Fast Attack equipped on the Pokémon.
        fast_starts = []
        if frame.a.mode == "fast":
            fast = _fast(a)
            fast_starts.append(("a", fast.move_id))
            a = replace(a, pending_fast=fast.turns)
        if frame.b.mode == "fast":
            fast = _fast(b)
            fast_starts.append(("b", fast.move_id))
            b = replace(b, pending_fast=fast.turns)

        actual_casts = []
        tied = ca is not None and cb is not None and a.current.combatant.attack == b.current.combatant.attack
        if frame.cmp_tie_winner is not None and not tied:
            raise ValueError("Recorded CMP tie winner requires an equal-Attack charge exchange")
        if tied and frame.cmp_tie_winner is None:
            raise ValueError("Unobserved CMP tie order cannot be guessed")
        if ca or cb:
            order = (("a", "b") if ca and not cb else
                     ("b", "a") if cb and not ca else
                     cmp_order(a.current.combatant, b.current.combatant,
                               tie_breaker=frame.cmp_tie_winner))
            for who in order:
                if who == "a" and ca and a.current.combatant.hp and b.current.combatant.hp:
                    a, b, event = _charge(
                        a, b, ca, _BASE, _response_policy(b, frame.b), rng,
                        charge_multiplier=frame.a.charge_multiplier)
                    events.append("a:recorded_" + event + f":turn={elapsed + 1}")
                    actual_casts.append(("a", event.split(":", 2)[1]))
                elif who == "b" and cb and a.current.combatant.hp and b.current.combatant.hp:
                    b, a, event = _charge(
                        b, a, cb, _BASE, _response_policy(a, frame.a), rng,
                        charge_multiplier=frame.b.charge_multiplier)
                    events.append("b:recorded_" + event + f":turn={elapsed + 1}")
                    actual_casts.append(("b", event.split(":", 2)[1]))
        else:
            if (frame.a.post_charge_target is not None or
                    frame.b.post_charge_target is not None):
                raise ValueError("Post-charge window requested with no Charged Attack")
        casters = {side for side, _ in actual_casts}
        if ((frame.a.shield is not None and "b" not in casters) or
                (frame.b.shield is not None and "a" not in casters)):
            raise ValueError("Spurious shield answer without an incoming charge")
        if actual_casts:
            emit("after_charged")
            if action_observer is not None:
                for side, move_id in actual_casts:
                    action_observer(emitted_checkpoints - 1, side,
                                    "revealed_charged_move", move_id)
        if after_charge:
            # Mirror the native scheduler's queued Fast Attack completion.
            if a.pending_fast > 1:
                a = replace(a, pending_fast=1)
            if b.pending_fast > 1:
                b = replace(b, pending_fast=1)
        a, b = _fast_completions(a, b)
        emit("after_fast_resolution")
        if action_observer is not None:
            for side, move_id in fast_starts:
                action_observer(emitted_checkpoints - 1, side,
                                "revealed_fast_move", move_id)
        a, b = a.tick(), b.tick()
        elapsed += 1
        emit("after_tick")
        after_charge = ca is not None or cb is not None
        if after_charge:
            a = _post_swap(a, frame.a.post_charge_target)
            b = _post_swap(b, frame.b.post_charge_target)
            if frame.a.post_charge_target is not None:
                events.append(f"a:recorded_post_charge_swap:{a.active}:turn={elapsed}")
            if frame.b.post_charge_target is not None:
                events.append(f"b:recorded_post_charge_swap:{b.active}:turn={elapsed}")
            emit("after_post_charge_swap")

    if not a.remaining or not b.remaining:
        winner = "a" if a.remaining else "b" if b.remaining else None
        return BattleRecord(winner, "faint", elapsed, a, b, tuple(events),
                            mechanics_parity_status=(
                                "recorded_actions_experimental_not_game_replay_validated"))
    return BattleRecord(None, "recorded_actions_exhausted", elapsed, a, b,
                        tuple(events), mechanics_parity_status=(
                            "recorded_actions_experimental_not_game_replay_validated"))


def frames_from_json(raw: dict) -> tuple[TurnFrame, ...]:
    """Strict JSON input parser for a privately annotated turn sequence.

    This parser does not infer unseen turns, unknown incoming attacks, or
    missing shield/catch decisions. Initial full six-member state must be
    independently constructed and verified by the caller.
    """
    if (type(raw) is not dict or set(raw) != {"schema_version", "frames"} or
            type(raw["schema_version"]) is not int or raw["schema_version"] != 1 or
            type(raw["frames"]) is not list or not 1 <= len(raw["frames"]) <= 2000):
        raise ValueError("Invalid recorded-action JSON schema")
    parsed = []
    allowed_action = {"mode", "move_id", "target", "shield",
                      "post_charge_target", "undercharge", "charge_multiplier"}
    allowed_frame = {"turn", "a", "b", "cmp_tie_winner",
                     "forced_a_target", "forced_b_target"}
    for entry in raw["frames"]:
        if (type(entry) is not dict or
                not {"turn", "a", "b"} <= set(entry) or
                set(entry) - allowed_frame):
            raise ValueError("Malformed turn frame")
        sides = []
        for field in ("a", "b"):
            action = entry[field]
            if (type(action) is not dict or "mode" not in action or
                    set(action) - allowed_action):
                raise ValueError("Malformed side action")
            sides.append(TurnAction(**action))
        parsed.append(TurnFrame(
            entry["turn"], sides[0], sides[1],
            cmp_tie_winner=entry.get("cmp_tie_winner"),
            forced_a_target=entry.get("forced_a_target"),
            forced_b_target=entry.get("forced_b_target"),
        ))
    result = tuple(parsed)
    if any(frame.turn != i for i, frame in enumerate(result)):
        raise ValueError("Missing/out-of-order recorded turn frames")
    return result


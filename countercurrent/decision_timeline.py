"""Hindsight-free decision-time information sets for consented PvP replay coaching.

This module does not infer a hidden opponent or provide a battle-outcome
counterfactual. It reconstructs *only information explicitly observable at
or before each decision*. Later revelations never backfill earlier snapshots.

Callers keep files and recordings private. No automatic account roster,
screenshot capture, external network, source rank or GBL meta priors are used.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from hashlib import sha256
import json

EVENT_KINDS = frozenset({
    "opponent_reveal", "opponent_move_seen", "opponent_energy_estimate",
    "own_state_observation", "decision", "end",
})
DECISIONS = frozenset({
    "fast", "charge", "shield", "no_shield", "switch", "stay",
    "wait", "undercharge", "stop_playing",
})
_ENDS = frozenset({"win", "loss", "tie", "unknown"})
_PUBLIC_OPPONENT_ACTIONS = frozenset({"fast", "charged"})
_VALID_MOVE_TYPES = frozenset({"fast", "charged"})
_MAX_EVENTS = 5000


def _nonempty(value, what: str) -> str:
    if type(value) is not str or not value.strip():
        raise ValueError(what + " must be a nonempty string")
    if value.strip().casefold() in {"?", "unknown", "unseen", "none", "n/a"}:
        raise ValueError(what + " cannot invent an unseen value")
    return value


@dataclass(frozen=True)
class ReplayEvent:
    turn: int
    kind: str
    # A public ID is the first-sighting order, not secretly the opponent's
    # original in-game team array slot: 0 lead; 1/2 other distinct reveals.
    opponent_seen_index: int | None = None
    species_id: str | None = None
    move_id: str | None = None
    move_kind: str | None = None
    energy_min: int | None = None
    energy_max: int | None = None
    energy_basis: str | None = None
    own_hp: int | None = None
    own_energy: int | None = None
    own_shields: int | None = None
    opponent_shields: int | None = None
    choice: str | None = None
    result: str | None = None

    def __post_init__(self):
        if type(self.turn) is not int or not 0 <= self.turn <= 20000:
            raise ValueError("turn must be a nonnegative integer within 20000")
        if self.kind not in EVENT_KINDS:
            raise ValueError("unrecognized replay event type")
        if self.opponent_seen_index is not None and (
                type(self.opponent_seen_index) is not int or
                self.opponent_seen_index not in (0, 1, 2)):
            raise ValueError("opponent sighting index must be 0, 1 or 2")
        if self.energy_basis is not None and self.energy_basis not in {
                "player_inferred", "reviewed_fast_turn_count"}:
            raise ValueError("Opponent energy is inferred, never publicly displayed")
        for key in ("species_id", "move_id"):
            value = getattr(self, key)
            if value is not None:
                _nonempty(value, key)
        if self.move_kind is not None and self.move_kind not in _VALID_MOVE_TYPES:
            raise ValueError("Move kind must be fast or charged")
        for field, hi in (
                ("energy_min", 100), ("energy_max", 100),
                ("own_energy", 100), ("own_shields", 2),
                ("opponent_shields", 2), ("own_hp", 10000)):
            value = getattr(self, field)
            if value is not None and (
                    type(value) is not int or not 0 <= value <= hi):
                raise ValueError("Invalid " + field)
        if (self.energy_min is not None and self.energy_max is not None and
                self.energy_min > self.energy_max):
            raise ValueError("Inverted public opponent energy observation")
        required = {
            "opponent_reveal": {"opponent_seen_index", "species_id"},
            "opponent_move_seen": {"opponent_seen_index", "move_id", "move_kind"},
            "opponent_energy_estimate":
                {"opponent_seen_index", "energy_min", "energy_max", "energy_basis"},
            "own_state_observation": set(),
            "decision": {"choice"},
            "end": {"result"},
        }
        present = {k for k, v in vars(self).items()
                   if v is not None and k not in {"turn", "kind"}}
        allowed = {
            "opponent_reveal": {"opponent_seen_index", "species_id"},
            "opponent_move_seen": {"opponent_seen_index", "move_id", "move_kind"},
            "opponent_energy_estimate":
                {"opponent_seen_index", "energy_min", "energy_max", "energy_basis"},
            "own_state_observation": {
                "own_hp", "own_energy", "own_shields", "opponent_shields"},
            "decision": {"choice"},
            "end": {"result"},
        }
        if not required[self.kind] <= present or not present <= allowed[self.kind]:
            raise ValueError("Unexpected or missing replay event fields")
        if self.kind == "decision" and self.choice not in DECISIONS:
            raise ValueError("Unknown decision type")
        if self.kind == "end" and self.result not in _ENDS:
            raise ValueError("Invalid observed end result")
        if self.kind == "own_state_observation" and not present:
            raise ValueError("At least one own/public shield state required")


@dataclass(frozen=True)
class Replay:
    battle_id: str
    observed_date: date
    format_id: str
    events: tuple[ReplayEvent, ...]
    source_kind: str = "player_report"
    source_ref: str | None = None

    def __post_init__(self):
        _nonempty(self.battle_id, "battle_id")
        _nonempty(self.format_id, "format_id")
        if type(self.observed_date) is not date:
            raise ValueError("Exact calendar date required")
        if self.source_kind not in {"player_report", "recording_reviewed",
                                    "public_licensed_footage", "synthetic"}:
            raise ValueError("Replay source requires exact provenance kind")
        if self.source_ref is not None:
            _nonempty(self.source_ref, "source_ref")
        if type(self.events) is not tuple or not 1 <= len(self.events) <= _MAX_EVENTS:
            raise ValueError("Replay must contain 1..5000 explicit events")
        if any(not isinstance(e, ReplayEvent) for e in self.events):
            raise ValueError("Replay events must be validated objects")
        if any(a.turn > b.turn for a, b in zip(self.events, self.events[1:])):
            raise ValueError("Replay events must be chronological (same-turn order explicit)")
        if any(e.kind == "end" for e in self.events[:-1]):
            raise ValueError("End event must be last")
        if self.source_kind == "recording_reviewed" and self.source_ref is None:
            raise ValueError("Reviewed recording requires a provenance reference")


def replay_from_json(raw: dict) -> Replay:
    allowed = {"battle_id", "observed_date", "format_id", "events",
               "source_kind", "source_ref"}
    if type(raw) is not dict or set(raw) - allowed or not {
            "battle_id", "observed_date", "format_id", "events"} <= set(raw):
        raise ValueError("Unrecognized or missing replay fields")
    if type(raw["observed_date"]) is not str or type(raw["events"]) is not list:
        raise ValueError("Date/events must be date text and an ordered JSON array")
    events = []
    valid_fields = set(ReplayEvent.__dataclass_fields__)
    for i, event in enumerate(raw["events"]):
        if type(event) is not dict or set(event) - valid_fields or \
                not {"turn", "kind"} <= set(event):
            raise ValueError("Invalid event object at index " + str(i))
        events.append(ReplayEvent(**event))
    return Replay(
        raw["battle_id"], date.fromisoformat(raw["observed_date"]),
        raw["format_id"], tuple(events), raw.get("source_kind", "player_report"),
        raw.get("source_ref"),
    )


def decision_information_sets(replay: Replay) -> dict:
    """Reveal indexed opponent slots and moves only after their exact event.

    No win/loss attribution or evaluation uses future Pokémon. A user-reported
    own energy is kept independent from any unverifiable opponent energy
    estimate; unobserved energy stays None, never zero.
    """
    if not isinstance(replay, Replay):
        raise ValueError("Validated Replay required")
    known: list[str | None] = [None, None, None]
    moves: list[dict[str, set[str]]] = [
        {"fast": set(), "charged": set()} for _ in range(3)]
    energy: list[tuple[int, int, str, int, int] | None] = [None, None, None]
    own = {"own_hp": None, "own_energy": None,
           "own_shields": None, "opponent_shields": None}
    decisions = []
    seen_end = None
    for index, event in enumerate(replay.events):
        slot = event.opponent_seen_index
        if event.kind == "opponent_reveal":
            if slot == 0 and known[0] is not None and known[0] != event.species_id:
                raise ValueError("Opponent lead identity cannot change")
            if slot > 0 and known[0] is None:
                raise ValueError("An opponent backline cannot precede its lead")
            if slot > 0 and known[slot - 1] is None:
                raise ValueError("First-sighting opponent indices must be contiguous")
            if known[slot] is not None and known[slot] != event.species_id:
                raise ValueError("Opponent first-sighting index cannot change identity")
            if event.species_id in known and known[slot] != event.species_id:
                raise ValueError("Same opponent identity in multiple first-seen slots")
            known[slot] = event.species_id
        elif event.kind == "opponent_move_seen":
            if known[slot] is None:
                raise ValueError("A move cannot be observed for an unrevealed opponent")
            moves[slot][event.move_kind].add(event.move_id)
            if len(moves[slot]["fast"]) > 1 or len(moves[slot]["charged"]) > 2:
                raise ValueError("Observed ordinary move slots exceed supported count")
        elif event.kind == "opponent_energy_estimate":
            if known[slot] is None:
                raise ValueError("Opponent energy estimate before reveal")
            energy[slot] = (event.energy_min, event.energy_max, event.energy_basis,
                            event.turn, index)
        elif event.kind == "own_state_observation":
            for k in own:
                if getattr(event, k) is not None:
                    own[k] = {"value": getattr(event, k),
                              "reported_at_turn": event.turn,
                              "reported_at_event_index": index}
        elif event.kind == "decision":
            decisions.append({
                "event_index": index,
                "turn": event.turn,
                "choice": event.choice,
                "known_opponent_by_first_sighting": list(known),
                "unknown_opponent_count": known.count(None),
                "moves_actually_seen_at_decision": [
                    {"fast": sorted(m["fast"]), "charged": sorted(m["charged"])}
                    for m in moves],
                "opponent_energy_estimates_not_publicly_observed": [
                    ({"min": e[0], "max": e[1], "basis": e[2],
                      "estimated_at_turn": e[3],
                      "estimated_at_event_index": e[4]}
                     if e is not None else None) for e in energy],
                "last_reported_own_and_shield_values_not_current_state": dict(own),
                "unreported_state_changes_not_inferred": True,
                "future_backline_not_backfilled": True,
                "decision_quality_evaluated": False,
            })
        elif event.kind == "end":
            seen_end = event.result
    return {
        "battle_id": replay.battle_id,
        "format_id": replay.format_id,
        "observed_date": replay.observed_date.isoformat(),
        "source_kind_player_supplied_not_independently_certified":
            replay.source_kind,
        "source_ref_player_supplied": replay.source_ref,
        "events_digest_sha256": sha256(json.dumps(
            [vars(e) for e in replay.events], sort_keys=True,
            separators=(",", ":")).encode("utf-8")).hexdigest(),
        "decisions": decisions,
        "reported_outcome": seen_end,
        "complete_backline_revealed_by_end": seen_end is not None and all(x is not None for x in known),
        "currently_eligible_for_performance_ranking": False,
        "owner_roster_accessed": False,
        "future_opponent_identity_never_attached_to_prior_decision": True,
        "note": ("Only manually supplied information is included. A later-revealed "
                 "third Pokemon is not assumed known earlier. Own HP, energy, shields "
                 "and opponent energy reports are timestamped prior observations, "
                 "NOT guaranteed current state after unlogged turns/actions. This is "
                 "a hindsight firewall, not a validated play-quality verdict."),
    }


def main(argv=None) -> int:
    import argparse
    from pathlib import Path
    parser = argparse.ArgumentParser(
        description="Local, hindsight-free information-set replay audit")
    parser.add_argument("--input", required=True,
                        help="Private event-timeline JSON kept outside the Git repository")
    args = parser.parse_args(argv)
    from .today_log import _private_path
    path = _private_path(Path(args.input))
    with path.open(encoding="utf-8") as f:
        raw = json.load(f)
    print(json.dumps(decision_information_sets(replay_from_json(raw)),
                     indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Optional owner annotations; absent facts never mean zero or a bad decision."""
from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass
import json


DETAIL_COLUMNS = (
    "my_lead", "my_shields_used", "opp_shields_used", "shield_events",
    "switches", "turning_point", "problem_category",
)
OPTIONAL_BATTLE_COLUMNS = (*DETAIL_COLUMNS, "opponent_moves_seen")
SIDES = {"self", "opponent"}
PHASES = {"opening", "midgame", "endgame"}
PROBLEMS = {"team_matchup", "play_decision", "mixed", "unknown"}


def _text(value, label, *, optional=False, limit=500):
    if optional and value is None:
        return
    if type(value) is not str or not value.strip() or len(value) > limit:
        raise ValueError(f"{label} must be nonempty text (at most {limit} characters)")


def _timing(side, when, turn, phase):
    if type(side) is not str or side not in SIDES:
        raise ValueError("Event side must be self or opponent")
    _text(when, "Event when")
    if turn is not None and (type(turn) is not int or turn < 0):
        raise ValueError("Event turn must be a nonnegative integer or unknown")
    if phase is not None and (type(phase) is not str or phase not in PHASES):
        raise ValueError("Event phase must be opening, midgame, endgame or unknown")


@dataclass(frozen=True)
class ShieldUse:
    side: str
    when: str
    turn: int | None = None
    phase: str | None = None

    def __post_init__(self):
        _timing(self.side, self.when, self.turn, self.phase)


@dataclass(frozen=True)
class BattleSwitch:
    side: str
    when: str
    to_pokemon: str
    from_pokemon: str | None = None
    turn: int | None = None
    phase: str | None = None
    kind: str = "unknown"

    def __post_init__(self):
        _timing(self.side, self.when, self.turn, self.phase)
        _text(self.to_pokemon, "Switch to_pokemon")
        _text(self.from_pokemon, "Switch from_pokemon", optional=True)
        if type(self.kind) is not str or self.kind not in {"voluntary", "forced", "unknown"}:
            raise ValueError("Switch kind must be voluntary, forced or unknown")


def _events(raw, cls):
    if raw is None:
        return None
    if type(raw) is not list or any(type(item) is not dict for item in raw):
        raise ValueError(f"{cls.__name__} events must be an array of objects")
    try:
        return tuple(cls(**item) for item in raw)
    except TypeError as exc:
        raise ValueError(f"Invalid {cls.__name__} event fields") from exc


@dataclass(frozen=True)
class BattleDetails:
    my_lead: str | None = None
    my_shields_used: int | None = None
    opp_shields_used: int | None = None
    shield_events: tuple[ShieldUse, ...] | None = None
    switches: tuple[BattleSwitch, ...] | None = None
    turning_point: str | None = None
    problem_category: str | None = None

    def __post_init__(self):
        _text(self.my_lead, "my_lead", optional=True)
        _text(self.turning_point, "turning_point", optional=True)
        for count in (self.my_shields_used, self.opp_shields_used):
            if count is not None and (type(count) is not int or not 0 <= count <= 2):
                raise ValueError("Shields used must be an integer from 0 to 2 or unknown")
        for events, cls in ((self.shield_events, ShieldUse), (self.switches, BattleSwitch)):
            if events is not None and (type(events) is not tuple or
                                       any(type(e) is not cls for e in events)):
                raise ValueError(f"Expected validated {cls.__name__} events or unknown")
            # Preserve list order as written; check numeric timing only where known.
            turns = [e.turn for e in events or () if e.turn is not None]
            if turns != sorted(turns):
                raise ValueError("Event turns must be in chronological order")
        counts = Counter(e.side for e in self.shield_events or ())
        for side, total in (("self", self.my_shields_used), ("opponent", self.opp_shields_used)):
            if counts[side] > 2 or (total is not None and counts[side] > total):
                raise ValueError("Recorded shield events exceed the shields used")
        if self.problem_category is not None:
            if type(self.problem_category) is not str or self.problem_category not in PROBLEMS:
                raise ValueError("Unknown problem_category")
            if self.problem_category != "unknown" and self.turning_point is None:
                raise ValueError("A problem attribution needs a turning_point explaining it")

    @classmethod
    def from_json(cls, raw):
        if type(raw) is not dict or set(raw) - set(DETAIL_COLUMNS):
            raise ValueError("Invalid battle_details fields")
        values = dict(raw)
        for field, event_type in (("shield_events", ShieldUse), ("switches", BattleSwitch)):
            if field in values:
                values[field] = _events(values[field], event_type)
        return cls(**values)

    def as_record(self):
        result = asdict(self)
        for field in ("shield_events", "switches"):
            if result[field] is not None:
                result[field] = list(result[field])
        return result


def details_from_csv(row):
    """Blank totals/events are unknown. Event lists may be partial, even []."""
    values = {}
    for field in DETAIL_COLUMNS:
        raw = (row.get(field) or "").strip()
        if not raw:
            continue
        if field == "my_lead" and raw.casefold() in {"?", "unknown", "unseen"}:
            continue
        if field in {"my_shields_used", "opp_shields_used", "shield_events", "switches"}:
            try:
                values[field] = json.loads(raw)
            except ValueError as exc:
                raise ValueError(f"Invalid JSON in {field}") from exc
            if values[field] is None:
                raise ValueError(f"Leave {field} blank for unknown; JSON null is not a value")
        else:
            values[field] = raw
    return BattleDetails.from_json(values) if values else None


def moves_from_csv(row):
    raw = (row.get("opponent_moves_seen") or "").strip()
    if not raw:
        return ()
    try:
        values = json.loads(raw)
    except ValueError as exc:
        raise ValueError("Invalid JSON in opponent_moves_seen") from exc
    if type(values) is not list or any(type(p) is not list or len(p) != 2 or
            any(type(s) is not str or not s.strip() for s in p) for p in values):
        raise ValueError("opponent_moves_seen must be an array of [Pokemon, move] pairs")
    return tuple(tuple(p) for p in values)

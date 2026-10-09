"""Observed, unforced shield decisions. Missing observations stay missing."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date
import json

from .evidence_schema import require_json_array, validate_evidence_bounds

KINDS = {"firsthand", "crowdsourced", "published_footage", "tournament"}

@dataclass(frozen=True)
class ShieldEvent:
    source: str
    battle_id: str
    event_id: str
    date: date
    format_id: str
    league: str
    source_kind: str
    role: str
    defender: str
    attacker: str
    shields_available: int
    action: str
    rating: int | None = None
    previous_attacks_seen: tuple[str, ...] = ()

    def __post_init__(self):
        if any(not isinstance(getattr(self, field), str) or not getattr(self, field).strip()
               for field in ("source", "battle_id", "event_id", "format_id", "league", "defender", "attacker")):
            raise ValueError("Missing event identity or Pokémon")
        if type(self.date) is not date:
            raise ValueError("Invalid date")
        if self.source_kind not in KINDS or self.role not in ("opponent", "self"):
            raise ValueError("Invalid source provenance or actor")
        if self.action not in ("shield", "no_shield") or type(self.shields_available) is not int or not 1 <= self.shields_available <= 2:
            raise ValueError("Record only real choices when a shield was available")
        if self.rating is not None and (type(self.rating) is not int or not 0 <= self.rating <= 5000):
            raise ValueError("Invalid rating")
        if type(self.previous_attacks_seen) is not tuple or any(
                not isinstance(x, str) or not x.strip()
                for x in self.previous_attacks_seen):
            raise ValueError("Invalid revealed attack history")

    @property
    def battle_key(self):
        return (self.source, self.battle_id)

    @property
    def key(self):
        return (self.source, self.battle_id, self.event_id)

def load_events(lines):
    seen = {}
    for n, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            raw = json.loads(line)
            if type(raw) is not dict or set(raw) - set(ShieldEvent.__dataclass_fields__):
                raise ValueError("Unexpected fields")
            raw["date"] = date.fromisoformat(raw["date"])
            raw["previous_attacks_seen"] = require_json_array(
                raw.get("previous_attacks_seen", []), "previous_attacks_seen")
            event = ShieldEvent(**raw)
        except (TypeError, ValueError, KeyError) as exc:
            raise ValueError(f"Invalid shield event line {n}: {exc}") from exc
        if event.key in seen and seen[event.key] != event:
            raise ValueError("Conflicting duplicate event")
        seen[event.key] = event
    return tuple(seen.values())

def scope_events(events, *, format_id, league, source_kind, role, as_of,
                 max_age_days=30, rating_min=None, rating_max=None):
    if (type(as_of) is not date or
            source_kind not in KINDS or role not in ("opponent", "self") or
            not isinstance(format_id,str) or not format_id.strip() or
            not isinstance(league,str) or not league.strip()):
        raise ValueError("Invalid evidence scope")
    validate_evidence_bounds(max_age_days=max_age_days,
                             rating_min=rating_min, rating_max=rating_max)
    unique = {}
    for e in events:
        if e.key in unique and unique[e.key] != e:
            raise ValueError("Conflicting duplicate event")
        unique[e.key] = e
    output = []
    for e in unique.values():
        if e.format_id != format_id or e.league != league or e.source_kind != source_kind or e.role != role:
            continue
        age = (as_of - e.date).days
        if not 0 <= age <= max_age_days:
            continue
        if rating_min is not None and (e.rating is None or e.rating < rating_min):
            continue
        if rating_max is not None and (e.rating is None or e.rating > rating_max):
            continue
        output.append(e)
    return tuple(sorted(output, key=lambda r: (r.date, *r.key)))

class InsufficientTemporalSeparation(ValueError):
    """Calendar dates cannot support a strictly forward held-out evaluation."""


def chronological_split(events, *, holdout=.25):
    """Split whole battles across distinct observed calendar dates.

    Observations contain dates, not precise timestamps. All records from each
    battle and date stay together; never order same-day IDs as if they were
    temporal evidence. Without at least two different dates, callers abstain.
    """
    if type(holdout) not in (float, int) or not 0 < holdout < 1:
        raise ValueError("Invalid holdout")
    groups = {}
    for e in events:
        groups.setdefault(e.battle_key, []).append(e)
    if len(groups) < 2:
        raise ValueError("Need distinct battles for holdout")
    by_day = {}
    for key, group in groups.items():
        dates = {e.date for e in group}
        if len(dates) != 1:
            raise ValueError("Inconsistent dates within a battle")
        day = next(iter(dates))
        by_day.setdefault(day, []).append(key)
    days = sorted(by_day)
    if len(days) < 2:
        raise InsufficientTemporalSeparation(
            "All battles have the same calendar date; no forward holdout")
    for day in days:
        by_day[day].sort()
    target_test_battles = len(groups) * holdout
    train_count = 0
    best = None
    cut = None
    for index, day in enumerate(days[:-1], 1):
        train_count += len(by_day[day])
        test_count = len(groups) - train_count
        score = (abs(test_count - target_test_battles), -test_count)
        if best is None or score < best:
            best, cut = score, index
    train = tuple(e for day in days[:cut] for key in by_day[day] for e in groups[key])
    test = tuple(e for day in days[cut:] for key in by_day[day] for e in groups[key])
    return train, test

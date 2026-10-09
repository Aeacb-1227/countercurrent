"""Human charge-timing and switching opportunities observed in recordings.

A held charge is NOT an observed choice unless a charge was demonstrably
available. A stay is NOT an observed choice unless the switch timer was
unlocked and a usable bench member existed. Neither should be auto-inferred
from ordinary fast moves. No private opponent-team information is a feature.
"""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date
import json

from .decision_evidence import KINDS
from .evidence_schema import require_json_array, validate_evidence_bounds

KINDS_ALLOWED = frozenset(KINDS)
CHOICES = {"charge_timing": frozenset({"throw", "hold"}),
           "switch_timing": frozenset({"switch", "stay"})}
PROOFS = {"charge_timing": "charged_attack_ready_by_move_count",
          "switch_timing": "timer_unlocked_and_bench_available"}


@dataclass(frozen=True)
class ActionOpportunity:
    source: str
    battle_id: str
    event_id: str
    date: date
    format_id: str
    league: str
    source_kind: str
    role: str
    kind: str
    actor_species: str
    opposing_species: str
    action: str
    eligibility_proof: str
    actor_shields: int
    opposing_shields: int
    evidence_ref: str
    rating: int | None = None
    publicly_revealed_opponent: tuple[str, ...] = ()

    def __post_init__(self):
        for key in ("source", "battle_id", "event_id", "format_id", "league",
                    "actor_species", "opposing_species"):
            x = getattr(self, key)
            if not isinstance(x, str) or not x.strip():
                raise ValueError(f"Invalid {key}")
        if type(self.date) is not date:
            raise ValueError("Invalid date")
        if self.source_kind not in KINDS_ALLOWED or self.role not in ("opponent", "self"):
            raise ValueError("Unknown source kind or role")
        if self.kind not in CHOICES:
            raise ValueError("Unknown decision kind")
        if self.action not in CHOICES[self.kind]:
            raise ValueError("Action is not valid for decision kind")
        if self.eligibility_proof != PROOFS[self.kind]:
            raise ValueError("Missing verified action opportunity")
        for key in ("actor_shields", "opposing_shields"):
            x = getattr(self,key)
            if type(x) is not int or x not in (0, 1, 2):
                raise ValueError(f"Invalid {key}")
        if not isinstance(self.evidence_ref, str) or not self.evidence_ref.strip():
            raise ValueError("Every action opportunity requires a reviewable evidence reference")
        if self.rating is not None and (type(self.rating) is not int or not 0 <= self.rating <= 5000):
            raise ValueError("Invalid rating")
        if (not isinstance(self.publicly_revealed_opponent, tuple)
                or len(self.publicly_revealed_opponent) > 2
                or any(not isinstance(x,str) or not x for x in self.publicly_revealed_opponent)
                or len(set(self.publicly_revealed_opponent)) != len(self.publicly_revealed_opponent)):
            raise ValueError("Invalid revealed-opponent state")

    @property
    def key(self):
        return self.source, self.battle_id, self.event_id

    @property
    def battle_key(self):
        return self.source, self.battle_id


def read_opportunities(lines):
    """Parse JSONL with strict unknown-field rejection and exact duplicate handling."""
    seen = {}
    valid_fields = set(ActionOpportunity.__dataclass_fields__)
    for i,line in enumerate(lines,1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
            if type(obj) is not dict or set(obj) - valid_fields:
                raise ValueError("Unexpected fields")
            obj["date"] = date.fromisoformat(obj["date"])
            obj["publicly_revealed_opponent"] = require_json_array(
                obj.get("publicly_revealed_opponent", []), "publicly_revealed_opponent")
            row = ActionOpportunity(**obj)
        except (ValueError,TypeError,KeyError) as exc:
            raise ValueError(f"Invalid opportunity on line {i}: {exc}") from exc
        if row.key in seen and seen[row.key] != row:
            raise ValueError(f"Conflicting action opportunity {row.key}")
        seen[row.key] = row
    return tuple(seen.values())


def scope_opportunities(events, *, as_of: date, format_id: str, league: str,
                        source_kind: str, role: str, kind: str,
                        max_age_days: int = 30, rating_min: int | None = None,
                        rating_max: int | None = None):
    if (type(as_of) is not date or not format_id or not league or
            source_kind not in KINDS_ALLOWED or role not in ("self","opponent")
            or kind not in CHOICES or type(max_age_days) is not int or max_age_days < 0):
        raise ValueError("Invalid decision analysis scope")
    validate_evidence_bounds(max_age_days=max_age_days,
                             rating_min=rating_min, rating_max=rating_max)
    unique = {}
    for row in events:
        if row.key in unique and unique[row.key] != row:
            raise ValueError("Conflicting opportunity")
        unique[row.key] = row
    out = []
    for row in unique.values():
        if (row.format_id, row.league, row.source_kind, row.role, row.kind) != (
                format_id, league, source_kind, role, kind):
            continue
        age = (as_of - row.date).days
        if age < 0 or age > max_age_days:
            continue
        if (rating_min is not None or rating_max is not None) and row.rating is None:
            continue
        if rating_min is not None and row.rating < rating_min:
            continue
        if rating_max is not None and row.rating > rating_max:
            continue
        out.append(row)
    return tuple(sorted(out,key=lambda e:(e.date,*e.key)))

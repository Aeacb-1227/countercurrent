"""Observed charged-move casts; never infer an equipped second attack.

A cast is observed *after* the defender's shield decision. The predictive
context contains only information known BEFORE that cast. Current charged move
is a training label, not a model input. Estimates are observed cast mixtures,
NOT probabilities of attacks being equipped or optimal bait choices.
"""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date
import json

from .decision_evidence import KINDS
from .evidence_schema import require_json_array, validate_evidence_bounds


@dataclass(frozen=True)
class CastContext:
    format_id: str
    league: str
    source_kind: str
    role: str
    actor_species: str
    facing_species: str
    actor_shields: int
    opposing_shields: int
    previously_revealed_casts: tuple[str, ...] = ()

    def __post_init__(self):
        if self.source_kind not in KINDS or self.role not in ("self","opponent"):
            raise ValueError("Unrecognized cast source or role")
        for key in ("format_id","league","actor_species","facing_species"):
            val=getattr(self,key)
            if not isinstance(val,str) or not val.strip():
                raise ValueError(f"Invalid {key}")
        for key in ("actor_shields","opposing_shields"):
            val=getattr(self,key)
            if type(val) is not int or not 0<=val<=2:
                raise ValueError(f"Invalid {key}")
        if not isinstance(self.previously_revealed_casts,tuple) or any(
                not isinstance(x,str) or not x for x in self.previously_revealed_casts):
            raise ValueError("Invalid previous cast history")


@dataclass(frozen=True)
class CastRecord:
    source: str
    battle_id: str
    event_id: str
    date: date
    context: CastContext
    cast_move: str
    evidence_ref: str
    rating: int | None = None

    def __post_init__(self):
        for k in ("source","battle_id","event_id","cast_move","evidence_ref"):
            v=getattr(self,k)
            if not isinstance(v,str) or not v.strip():
                raise ValueError(f"Missing {k}")
        if type(self.date) is not date:
            raise ValueError("Missing cast date")
        if self.rating is not None and (type(self.rating) is not int or not 0<=self.rating<=5000):
            raise ValueError("Invalid rating")

    @property
    def battle_key(self):
        return self.source,self.battle_id

    @property
    def key(self):
        return self.source,self.battle_id,self.event_id


def read_casts(lines):
    """Strict JSONL schema with separate, label-free context and outcome."""
    seen={}
    keys=set(CastRecord.__dataclass_fields__)
    context_keys=set(CastContext.__dataclass_fields__)
    for num,line in enumerate(lines,1):
        if not line.strip():
            continue
        try:
            value=json.loads(line)
            if type(value) is not dict or set(value)-keys:
                raise ValueError("Unexpected cast record fields")
            info=value["context"]
            if type(info) is not dict or set(info)-context_keys:
                raise ValueError("Unexpected cast context fields")
            info=dict(info)
            info["previously_revealed_casts"]=require_json_array(
                info.get("previously_revealed_casts",[]), "previously_revealed_casts")
            value["context"]=CastContext(**info)
            value["date"]=date.fromisoformat(value["date"])
            record=CastRecord(**value)
        except (ValueError,TypeError,KeyError) as exc:
            raise ValueError(f"Invalid cast at line {num}: {exc}") from exc
        if record.key in seen and seen[record.key]!=record:
            raise ValueError("Conflicting duplicate cast")
        seen[record.key]=record
    return tuple(seen.values())


def validate_casts_against_catalog(records, catalog):
    """Reject impossible ordinary equipped sets, not only unknown move IDs.

    Individual rows and all rows for one source/battle/side/species must fit at
    most two ordinary Charged Attack slots. The source can declare many legal
    moves for a species, but one specimen cannot equip all of them at once.
    Super Max third/extra attacks are NOT supported by this cast-evidence
    path and must have a separately reviewed mechanic-aware schema.
    """
    observed_by_actor = {}
    for r in records:
        p=catalog.species.get(r.context.actor_species)
        if p is None:
            raise ValueError(f"Unknown species/form in pinned catalog: {r.context.actor_species}")
        if r.cast_move not in p["chargedMoves"]:
            raise ValueError(f"Cast {r.cast_move} is not a selectable charged move for {r.context.actor_species}")
        if any(m not in p["chargedMoves"] for m in r.context.previously_revealed_casts):
            raise ValueError("Previously observed casts conflict with pinned moveset")
        moves = {*r.context.previously_revealed_casts, r.cast_move}
        if len(moves) > 2:
            raise ValueError("More than two ordinary charged moves implied by one cast history")
        actor=(r.source,r.battle_id,r.context.role,r.context.actor_species)
        already=observed_by_actor.setdefault(actor,set())
        already.update(moves)
        if len(already)>2:
            raise ValueError("More than two ordinary charged moves observed in one battle")
    return True


def select_casts(events, *, as_of: date, format_id: str, league: str,
                 source_kind: str, role: str, species: str,
                 max_age_days=30,rating_min=None,rating_max=None):
    if (type(as_of) is not date or not format_id or not league or
            source_kind not in KINDS or role not in ("self","opponent") or
            not species or type(max_age_days) is not int or max_age_days<0):
        raise ValueError("Invalid cast selection")
    validate_evidence_bounds(max_age_days=max_age_days,
                             rating_min=rating_min, rating_max=rating_max)
    seen={}
    for e in events:
        if e.key in seen and e!=seen[e.key]:
            raise ValueError("Conflicting duplicate cast")
        seen[e.key]=e
    chosen=[]
    for e in seen.values():
        c=e.context
        if (c.format_id,c.league,c.source_kind,c.role,c.actor_species)!=(
                format_id,league,source_kind,role,species):
            continue
        age=(as_of-e.date).days
        if not 0<=age<=max_age_days:
            continue
        if (rating_min is not None or rating_max is not None) and e.rating is None:
            continue
        if rating_min is not None and e.rating<rating_min:
            continue
        if rating_max is not None and e.rating>rating_max:
            continue
        chosen.append(e)
    return tuple(sorted(chosen,key=lambda e:(e.date,*e.key)))

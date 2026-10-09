"""Roster-independent strategic rankings and *separate* build-gap advice.

This module only annotates an ALREADY objectively ranked candidate collection.
It cannot generate PvP strength from a player's Pokémon collection, scarcity,
Elite TM supply, popularity, or rarity. No evidence => no ranked priority list.
"""
from __future__ import annotations
from dataclasses import dataclass
import json

from .roster import Roster, verify_specimen_moves

QUALITY = frozenset({"hypothesis", "simulated_unvalidated", "heldout_tested"})
VALID_GAP = frozenset({
    "ready_move_confirmed", "owned_move_access_unverified",
    "owned_needs_move_change", "owned_build_incomplete",
    "owned_no_specimen_details", "owned_form_unresolved",
    "ownership_unknown", "not_owned_confirmed",
})


@dataclass(frozen=True)
class RankedCandidate:
    """Strategic evidence supplied by an independent optimizer, not this overlay."""
    species_id: str
    fast_move: str
    charged_moves: tuple[str, ...]
    format_id: str
    objective_rank: int
    score_reference: str
    evidence_quality: str = "hypothesis"
    rules_verified: bool = False
    cp_cap: int = 1500

    def __post_init__(self):
        for x in (self.species_id,self.fast_move,self.format_id,self.score_reference):
            if not isinstance(x,str) or not x.strip():
                raise ValueError("Candidate requires an exact identity and evidence citation")
        if (not isinstance(self.charged_moves,tuple) or not 1 <= len(self.charged_moves) <= 2 or
                len(set(self.charged_moves))!=len(self.charged_moves) or
                any(not isinstance(x,str) or not x for x in self.charged_moves)):
            raise ValueError("A candidate must specify one or two charged moves")
        if type(self.objective_rank) is not int or self.objective_rank<1:
            raise ValueError("Objective ranks start at 1")
        if self.evidence_quality not in QUALITY:
            raise ValueError("Unsupported evidence quality")
        if type(self.rules_verified) is not bool or type(self.cp_cap) is not int or self.cp_cap<10:
            raise ValueError("Invalid verified-rules or CP cap status")


def parse_ranked_jsonl(lines) -> tuple[RankedCandidate,...]:
    seen=set()
    ranks=set()
    rows=[]
    for line_number,line in enumerate(lines,1):
        if not line.strip():
            continue
        try:
            item=json.loads(line)
            if type(item) is not dict or set(item)-set(RankedCandidate.__dataclass_fields__):
                raise ValueError("Unexpected candidate fields")
            item["charged_moves"]=tuple(item["charged_moves"])
            row=RankedCandidate(**item)
        except (ValueError,TypeError,KeyError) as e:
            raise ValueError(f"Invalid objective candidate on line {line_number}: {e}") from e
        key=(row.species_id,row.fast_move,tuple(sorted(row.charged_moves)),row.format_id)
        if key in seen or row.objective_rank in ranks:
            raise ValueError("Objective candidate identity or rank repeated")
        seen.add(key)
        ranks.add(row.objective_rank)
        rows.append(row)
    return tuple(sorted(rows,key=lambda r:r.objective_rank))


def _move_access(candidate, catalog):
    species=catalog.species.get(candidate.species_id)
    if species is None:
        raise ValueError(f"Unknown species/form in pinned source: {candidate.species_id}")
    if candidate.fast_move not in species["fastMoves"] or any(
            x not in species["chargedMoves"] for x in candidate.charged_moves):
        raise ValueError(f"Source-declared moveset mismatch: {candidate.species_id}")
    selected=(candidate.fast_move,*candidate.charged_moves)
    return {
        "elite_source_flags":[x for x in selected if x in species.get("eliteMoves",())],
        "legacy_source_flags":[x for x in selected if x in species.get("legacyMoves",())],
        "source_release_flag":species["released"],
    }


def _assess(candidate, roster, catalog):
    move=_move_access(candidate,catalog)
    ownership=roster.ownership(candidate.species_id)
    variants=roster.specimens_for(candidate.species_id)
    status=""
    if ownership=="not_owned_confirmed":
        status="not_owned_confirmed"
        next_step="Evaluate realistic acquisition route; release/access unverified"
    elif ownership=="owned_form_unresolved":
        status="owned_form_unresolved"
        next_step="Confirm exact owned regional/form identity"
    elif ownership=="ownership_unknown":
        status="ownership_unknown"
        next_step="Check collection; do not assume species is missing"
    elif not variants:
        status="owned_no_specimen_details"
        next_step="Inspect owned build and current equipped moves"
    else:
        matched=[]
        for s in variants:
            if (s.move_evidence!="unknown" and
                s.fast_move==candidate.fast_move and
                set(candidate.charged_moves).issubset(s.charged_moves)):
                matched.append(s)
        if matched:
            ready=[s for s in matched if s.build_ready is True and
                   s.cp is not None and s.cp<=candidate.cp_cap]
            if ready:
                status="ready_move_confirmed"
                next_step="Verify current format legality before selecting"
            elif any(s.build_ready is False for s in matched):
                status="owned_build_incomplete"
                next_step="Verify candy/dust/level requirements to finish build"
            else:
                status="owned_move_access_unverified"
                next_step="Move set confirmed; verify CP, readiness and format eligibility"
        elif any(s.move_evidence!="unknown" for s in variants):
            status="owned_needs_move_change"
            next_step="Compare current moves with desired set; assess TM feasibility"
        else:
            status="owned_move_access_unverified"
            next_step="Verify equipped moves; no assumption about Elite TM access"
    return status, next_step, move


def prioritize_build_gaps(candidates, roster: Roster, catalog, *, format_id: str):
    """Return fixed objective order plus readiness/gap overlays.

    The 'build_priorities' subset excludes only confirmed-ready candidates;
    it keeps ownership-unknown candidates visible as CHECK rather than missing.
    No score is adjusted by roster/Elite TM/rarity or personal resources.
    """
    ordered=tuple(sorted(candidates,key=lambda r:r.objective_rank))
    if not ordered:
        return {"status":"insufficient_objective_evidence", "evaluated":0,
                "objective_rankings":[], "build_priorities":[]}
    if any(x.format_id != format_id for x in ordered):
        raise ValueError("Cannot pool candidate scores from different formats")
    if len({x.objective_rank for x in ordered})!=len(ordered):
        raise ValueError("Duplicate objective ranks")
    audits=verify_specimen_moves(roster,catalog)
    conflicts={x["specimen_id"] for x in audits if x["status"] in (
        "moveset_source_conflict","form_not_in_pinned_source")}
    result=[]
    for candidate in ordered:
        status,step,source_flags=_assess(candidate,roster,catalog)
        if any(s.specimen_id in conflicts for s in roster.specimens_for(candidate.species_id)):
            step+="; repair any conflicting specimen move records"
        result.append({
            "objective_rank":candidate.objective_rank,
            "species_id":candidate.species_id,
            "fast_move":candidate.fast_move,
            "charged_moves":list(candidate.charged_moves),
            "objective_reference":candidate.score_reference,
            "objective_quality":candidate.evidence_quality,
            "rules_verified":candidate.rules_verified,
            "build_status":status,
            "next_step":step,
            **source_flags,
        })
    return {
        "status":"ranked_from_external_objective_evidence",
        "format_id":format_id,
        "evaluated":len(result),
        "objective_rankings":result,
        "build_priorities":[x for x in result if x["build_status"]!="ready_move_confirmed"],
        "warning":("Order is copied unchanged from independent strategic evidence; "
                   "not a new meta ranking. Ownership unknown means unknown, "
                   "and a source Elite/legacy flag is not proof of TM availability. "
                   "Unverified rules/holdout quality must be shown before investing."),
    }

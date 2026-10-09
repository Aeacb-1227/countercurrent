"""Unranked account readiness checks; absolutely no strategic ranking.

Until an independently validated whole-team optimizer is available, input
order, stat product, roster ownership, resource costs and account moves must
NOT be repackaged as strategic priority. This module cannot assign ranks.
"""
from __future__ import annotations
from dataclasses import dataclass
import json

from .roster import Roster, verify_specimen_moves

QUALITY = frozenset({"unverified", "observed", "simulated_unvalidated"})


@dataclass(frozen=True)
class CandidateToCheck:
    """Unranked inspection target, not a strategic recommendation."""
    species_id: str
    fast_move: str
    charged_moves: tuple[str, ...]
    format_id: str
    evidence_reference: str = ""
    evidence_quality: str = "unverified"
    rules_verified: bool = False
    cp_cap: int = 1500

    def __post_init__(self):
        for key in ("species_id", "fast_move", "format_id"):
            value = getattr(self,key)
            if not isinstance(value,str) or not value.strip():
                raise ValueError("Candidate needs an exact Pokémon, move and format")
        if (not isinstance(self.charged_moves,tuple)
            or not 1 <= len(self.charged_moves) <= 2
            or len(set(self.charged_moves)) != len(self.charged_moves)
            or any(not isinstance(x,str) or not x for x in self.charged_moves)):
            raise ValueError("Candidate needs one or two nonduplicate charged moves")
        if not isinstance(self.evidence_reference,str):
            raise ValueError("Invalid observation reference")
        if self.evidence_quality not in QUALITY:
            raise ValueError("Unknown observation quality")
        if type(self.rules_verified) is not bool or type(self.cp_cap) is not int or self.cp_cap < 10:
            raise ValueError("Invalid rules/CP fields")


def parse_unranked_jsonl(lines) -> tuple[CandidateToCheck, ...]:
    """Reject legacy rank/score fields rather than inadvertently endorsing them."""
    rows = []
    seen = set()
    fields = set(CandidateToCheck.__dataclass_fields__)
    for n,line in enumerate(lines,1):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
            if type(item) is not dict:
                raise ValueError("Expected JSON object")
            prohibited = {"objective_rank", "strategic_rank", "rank",
                          "strategic_score", "objective_score", "score_reference"}
            if prohibited & set(item):
                raise ValueError(
                    "Strategic ranks/scores are disabled until the complete validated "
                    "team optimizer exists; submit an unranked candidate"
                )
            if set(item) - fields:
                raise ValueError("Unexpected candidate fields")
            item = dict(item)
            item["charged_moves"] = tuple(item["charged_moves"])
            candidate = CandidateToCheck(**item)
        except (ValueError,TypeError,KeyError) as err:
            raise ValueError(f"Invalid unranked candidate on line {n}: {err}") from err
        key=(candidate.species_id,candidate.fast_move,
             tuple(sorted(candidate.charged_moves)),candidate.format_id)
        if key in seen:
            raise ValueError("Duplicate unranked candidate")
        seen.add(key)
        rows.append(candidate)
    # Alphabetical display is not a strategic recommendation or preference.
    return tuple(sorted(rows,key=lambda r:(
        r.species_id,r.fast_move,tuple(sorted(r.charged_moves)))))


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



def inspect_build_readiness(candidates, roster: Roster, catalog, *, format_id: str):
    """Produce only alphabetically displayed roster/moveset inspection results.

    No strategic rank, score, priority number, or suggested *next build* is
    produced. Unknown ownership is not absence and move access is not presumed.
    """
    candidates=tuple(candidates)
    if not candidates:
        return {"status":"no_candidates_to_check",
                "strategy_ranking_status":"disabled_pending_validated_optimizer",
                "evaluated":0,"candidate_checks":[],"requires_attention":[],
                "confirmed_ready":[]}
    if any(x.format_id != format_id for x in candidates):
        raise ValueError("Cannot mix candidates from different formats")
    if len({
        (x.species_id,x.fast_move,tuple(sorted(x.charged_moves)),x.format_id)
        for x in candidates
    }) != len(candidates):
        raise ValueError("Duplicate candidates")

    audits=verify_specimen_moves(roster,catalog)
    conflicts={x["specimen_id"] for x in audits if x["status"] in (
        "moveset_source_conflict", "form_not_in_pinned_source")}
    output=[]
    for candidate in sorted(candidates,key=lambda x:(
            x.species_id,x.fast_move,tuple(sorted(x.charged_moves)))):
        state,step,source_flags=_assess(candidate,roster,catalog)
        if any(s.specimen_id in conflicts for s in roster.specimens_for(candidate.species_id)):
            step += "; repair conflicting specimen move records"
        output.append({
            "species_id":candidate.species_id,
            "fast_move":candidate.fast_move,
            "charged_moves":list(candidate.charged_moves),
            "evidence_reference":candidate.evidence_reference,
            "evidence_quality":candidate.evidence_quality,
            "rules_verified":candidate.rules_verified,
            "build_status":state,
            "inspection_action":step,
            **source_flags,
        })
    return {
        "status":"unranked_readiness_only",
        "strategy_ranking_status":"disabled_pending_validated_optimizer",
        "format_id":format_id,
        "evaluated":len(output),
        "display_order":"alphabetical_not_strategic",
        "candidate_checks":output,
        "requires_attention":[x for x in output
                              if x["build_status"]!="ready_move_confirmed"],
        "confirmed_ready":[x for x in output
                           if x["build_status"]=="ready_move_confirmed"],
        "warning":(
            "No strategic ranks, scores, or next-build priorities are generated. "
            "Inputs are unranked inspection subjects, not recommendations. "
            "Ownership and Elite/legacy flags do not affect strategic discovery. "
            "Unlisted means unknown, and source move access is not proof of possession."
        ),
    }

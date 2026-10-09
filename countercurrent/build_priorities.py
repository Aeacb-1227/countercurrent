"""Unranked roster/move readiness inspection, never strategic ranking.

This stage CANNOT issue build priorities. The full-team optimizer, rules and
human-behavior validations have not yet passed acceptance gates. Adding
numerical 'objective_rank' fields would manufacture credibility.
"""
from __future__ import annotations
from dataclasses import dataclass
import json

from .roster import Roster, verify_specimen_moves


@dataclass(frozen=True)
class MovesetInquiry:
    """A moveset to inspect. Inclusion is not a recommendation or priority."""
    species_id: str
    fast_move: str
    charged_moves: tuple[str, ...]
    format_id: str

    def __post_init__(self):
        if any(not isinstance(s,str) or not s.strip() for s in
               (self.species_id,self.fast_move,self.format_id)):
            raise ValueError("Exact species, fast move and format required")
        if (not isinstance(self.charged_moves,tuple) or
                not 1 <= len(self.charged_moves) <= 2 or
                len(set(self.charged_moves))!=len(self.charged_moves) or
                any(not isinstance(m,str) or not m for m in self.charged_moves)):
            raise ValueError("One or two unique charged moves required")


def parse_unranked_jsonl(lines) -> tuple[MovesetInquiry,...]:
    """Strictly refuse fabricated rankings/scores from unvalidated models."""
    found={}
    for line_number,line in enumerate(lines,1):
        if not line.strip():
            continue
        try:
            entry=json.loads(line)
            if type(entry) is not dict or set(entry)!=set(MovesetInquiry.__dataclass_fields__):
                raise ValueError("Only unranked moveset identity fields are accepted")
            record=MovesetInquiry(
                entry["species_id"],entry["fast_move"],
                tuple(entry["charged_moves"]),entry["format_id"])
        except (ValueError,TypeError,KeyError) as err:
            raise ValueError(f"Invalid unranked moveset at line {line_number}: {err}") from err
        key=(record.species_id,record.fast_move,record.charged_moves,record.format_id)
        found[key]=record
    return tuple(found[key] for key in sorted(found))


def _source_move_flags(item, catalog):
    pokemon=catalog.species.get(item.species_id)
    if pokemon is None:
        raise ValueError(f"Unknown species/form in pinned source: {item.species_id}")
    if item.fast_move not in pokemon["fastMoves"] or any(
            m not in pokemon["chargedMoves"] for m in item.charged_moves):
        raise ValueError(f"Source-declared moveset mismatch: {item.species_id}")
    moves=(item.fast_move,*item.charged_moves)
    return {
        "elite_source_flags":[m for m in moves if m in pokemon.get("eliteMoves",())],
        "legacy_source_flags":[m for m in moves if m in pokemon.get("legacyMoves",())],
        "source_release_flag":pokemon["released"],
    }


def _assess(item, roster: Roster, conflicts: set[str]):
    ownership=roster.ownership(item.species_id)
    all_specimens=roster.specimens_for(item.species_id)
    # A source-incompatible specimen cannot establish a ready moveset.
    specimens=tuple(s for s in all_specimens if s.specimen_id not in conflicts)
    if ownership=="not_owned_confirmed":
        return "not_owned_confirmed","User has specifically confirmed this exact form is not owned"
    if ownership=="owned_form_unresolved":
        return "owned_form_unresolved","Confirm which exact form is owned"
    if ownership=="ownership_unknown":
        return "ownership_unknown","Check collection; do not assume missing"
    if not specimens:
        if all_specimens:
            return "specimen_source_conflict","Correct source-incompatible specimen records"
        return "owned_no_specimen_details","Confirm current moves, level and build details"
    matched=[
        s for s in specimens if s.move_evidence!="unknown"
        and s.fast_move==item.fast_move
        and set(item.charged_moves).issubset(s.charged_moves)
    ]
    if matched:
        if any(s.build_ready is True for s in matched):
            return "equipped_and_build_marked_ready","Moves verified by owner or evidence; cup legality still unknown"
        if any(s.build_ready is False for s in matched):
            return "equipped_but_build_incomplete","Verify required powering up or move unlock"
        return "equipped_build_readiness_unknown","Verify build status and relevant cup rules"
    if any(s.move_evidence!="unknown" for s in specimens):
        return "owned_moveset_differs","Review move changes and whether Elite/legacy access is possible"
    return "owned_moves_unverified","Verify what moves are actually equipped"


def assess_readiness(inquiries, roster: Roster, catalog, *, format_id: str):
    """Return alphabetical inspections. No score, rank, priority or advice to invest."""
    inquiries=tuple(inquiries)
    if not inquiries:
        return {
            "status":"unranked_inspection_only", "ranking_available":False,
            "strategic_rankings":[], "build_priorities":[], "readiness_checks":[],
        }
    if any(item.format_id!=format_id for item in inquiries):
        raise ValueError("Cannot combine different formats")
    roster_audit=verify_specimen_moves(roster,catalog)
    conflicts={a["specimen_id"] for a in roster_audit if
               a["status"] in ("moveset_source_conflict","form_not_in_pinned_source")}
    rows=[]
    for item in sorted(inquiries,key=lambda x:(
            x.species_id,x.fast_move,x.charged_moves)):
        source=_source_move_flags(item,catalog)
        state,step=_assess(item,roster,conflicts)
        if any(s.specimen_id in conflicts for s in roster.specimens_for(item.species_id)):
            step+="; correct conflicting specimen records"
        rows.append({
            "species_id":item.species_id,
            "fast_move":item.fast_move,
            "charged_moves":list(item.charged_moves),
            "ownership_state":roster.ownership(item.species_id),
            "readiness_state":state,
            "next_verification_step":step,
            **source,
        })
    return {
        "status":"unranked_inspection_only",
        "format_id":format_id,
        "ranking_available":False,
        "strategic_rankings":[],
        "build_priorities":[],
        "readiness_checks":rows,
        "warning":(
            "No Pokémon or team is strategically ranked. These are alphabetical "
            "moveset inspections, not build recommendations. Only a future "
            "validated independent team optimizer may issue ranked build priorities. "
            "Ownership unknown is not unowned; Elite/legacy source flags are not "
            "proof of TM access or current legality."
        ),
    }

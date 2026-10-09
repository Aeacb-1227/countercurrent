"""Post-search build wishlist. Roster CANNOT influence competitive candidate scores.

An upstream optimizer supplies evidence-tagged competitive values independent
of ownership. This module only adds readiness and possible acquisition work.
"""
from __future__ import annotations
from dataclasses import dataclass
from math import isfinite

from .roster import Specimen, verify_move_access


@dataclass(frozen=True)
class Candidate:
    species_id: str
    fast_move: str
    charged_moves: tuple[str, ...]
    competitive_score: float
    evidence_ref: str
    score_kind: str = "research_hypothesis"

    def __post_init__(self):
        if not self.species_id or not self.fast_move or not self.evidence_ref:
            raise ValueError("Candidate requires species, moves and score provenance")
        if len(self.charged_moves) not in (1,2) or len(set(self.charged_moves))!=len(self.charged_moves):
            raise ValueError("Candidate must have one or two charged moves")
        if type(self.competitive_score) not in (float,int) or not isfinite(self.competitive_score):
            raise ValueError("Candidate requires a real, independently generated score")
        if self.score_kind not in {"research_hypothesis","mechanical_proxy","empirical_holdout"}:
            raise ValueError("Unknown evidence class")


def _outcome(candidate, specimens, catalog):
    relevant=[s for s in specimens if s.species_id==candidate.species_id]
    owned=[s for s in relevant if s.ownership=="owned_confirmed"]
    source=catalog.species[candidate.species_id]
    required={candidate.fast_move,*candidate.charged_moves}
    matched=[]
    for s in owned:
        equipped={x for x in (s.fast_move,*s.charged_moves) if x}
        if not required.issubset(equipped):
            continue
        verified=set(s.verified_moves)
        if required.issubset(verified) and s.build_state=="built_confirmed":
            matched.append(s.specimen_id)
    if matched:
        return "ready_verified", [], sorted(matched)

    if owned:
        possible=[]
        for s in owned:
            audit=verify_move_access(s,catalog)
            observed=set(s.verified_moves)
            # Do NOT call absent moves missing unless the inventory documents
            # a complete equipped set and otherwise verified.
            to_verify=sorted(required-observed)
            possible.append({"specimen_id":s.specimen_id,
                             "moves_needing_verification":to_verify,
                             "build_state":s.build_state,
                             "source_move_audit":audit["status"]})
        return "owned_needs_verification_or_build", possible, []

    if any(s.ownership=="confirmed_unowned" for s in relevant):
        return "acquisition_confirmed_missing", [], []
    unresolved_bases=[s.species_id.removeprefix("UNRESOLVED::")
                      for s in specimens if s.ownership=="owned_form_unresolved"]
    if any(candidate.species_id==base or
           candidate.species_id.startswith(base+"_") for base in unresolved_bases):
        return "verify_exact_form", [], []
    return "ownership_unknown", [], []


def build_priorities(candidates, specimens: tuple[Specimen,...], catalog):
    """Overlay on already-scored candidates; absolutely no roster-based score edits.

    Sorted descending by independent score, even if acquiring a Pokémon is
    expensive. Users may later choose a readiness view without altering the
    actual ranking. A status is not an estimate of build difficulty or cost.
    """
    candidates=tuple(candidates)
    specimens=tuple(specimens)
    identities=set()
    for item in candidates:
        identity=(item.species_id,item.fast_move,item.charged_moves)
        if identity in identities:
            raise ValueError("Duplicate candidate")
        identities.add(identity)
        source=catalog.species.get(item.species_id)
        if source is None:
            raise ValueError("Candidate species/form absent from pinned source")
        if item.fast_move not in source["fastMoves"] or any(
                m not in source["chargedMoves"] for m in item.charged_moves):
            raise ValueError("Candidate uses source-undeclared moves")
    for s in specimens:
        if s.ownership=="owned_confirmed" and s.species_id not in catalog.species:
            raise ValueError("Confirmed specific form not recognized in current catalog")
    output=[]
    for c in sorted(candidates,key=lambda x:(-x.competitive_score,x.species_id,
                                               x.fast_move,x.charged_moves)):
        status,checks,ready=_outcome(c,specimens,catalog)
        moves=catalog.species[c.species_id]
        output.append({
            "species_id":c.species_id,
            "fast_move":c.fast_move,
            "charged_moves":list(c.charged_moves),
            "competitive_score_unchanged":c.competitive_score,
            "score_kind":c.score_kind,
            "score_provenance":c.evidence_ref,
            "status":status,
            "ready_specimens":ready,
            "verification_tasks":checks,
            "source_elite_moves":sorted(set(
                [c.fast_move,*c.charged_moves]).intersection(moves.get("eliteMoves",[]))),
            "source_legacy_moves":sorted(set(
                [c.fast_move,*c.charged_moves]).intersection(moves.get("legacyMoves",[]))),
            "warning":"Do not infer move possession, account resources, or live availability from source learnset.",
        })
    return {
        "status":"roster_overlay_only_not_team_optimization",
        "candidates":output,
        "counts":{status:sum(x["status"]==status for x in output) for status in
            ("ready_verified","owned_needs_verification_or_build",
             "acquisition_confirmed_missing","verify_exact_form","ownership_unknown")},
        "note":"Ranking is supplied by independent candidate search; roster never alters score or removes candidates.",
    }

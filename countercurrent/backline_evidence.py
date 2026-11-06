"""Conditional observed backline evidence with explicit censoring.

This is *not* a closed-world hidden-team oracle. An unseen team member is
unknown, not negative evidence. Complete teams can be overrepresented because
longer, more competitive battles reveal more Pokémon.
"""
from __future__ import annotations
from collections import Counter
from datetime import date

from .observations import KINDS
from .evidence_schema import validate_evidence_bounds


def _missing_reveals(revealed, observed):
    """Count requested members not positively seen, respecting multiplicity."""
    remaining=list(observed)
    missing=0
    for species in revealed:
        if species in remaining:
            remaining.remove(species)
        else:
            missing+=1
    return missing


def backline_evidence(rows, *, as_of: date, format_id: str, league: str,
                      source_kind: str, lead: str,
                      revealed_backline: tuple[str, ...] = (),
                      rating_min: int | None = None,
                      rating_max: int | None = None,
                      max_age_days: int = 30,
                      min_relevant_battles: int = 30,
                      min_complete_battles: int = 15,
                      min_complete_fraction: float = .5,
                      top_n: int = 10):
    """Return observed co-occurrences, never invented posterior probabilities.

    If revealed_backline is specified, only battles with *positive evidence*
    for that reveal participate. Observations where a slot was unseen cannot
    demonstrate absence of the revealed Pokémon and are reported as excluded
    uncertainty, not considered contradictory evidence.
    """
    if (type(as_of) is not date or source_kind not in KINDS or
            not all(isinstance(s,str) and s.strip() for s in (format_id,league,lead))
            or type(max_age_days) is not int or max_age_days<0
            or type(top_n) is not int or top_n<1):
        raise ValueError("Invalid evidence scope")
    if not isinstance(revealed_backline,tuple) or len(revealed_backline)>2 or any(
            not isinstance(x,str) or not x for x in revealed_backline):
        raise ValueError("Invalid explicit revealed Pokémon")
    if len(set(revealed_backline)) != len(revealed_backline):
        raise ValueError("Repeated revealed backline requires independent specimen verification")
    validate_evidence_bounds(max_age_days=max_age_days,
                             rating_min=rating_min, rating_max=rating_max)
    if (type(min_relevant_battles) is not int or min_relevant_battles < 1 or
            type(min_complete_battles) is not int or min_complete_battles < 1 or
            type(min_complete_fraction) not in (int,float) or
            not 0 <= min_complete_fraction <= 1):
        raise ValueError("Invalid confidence gating")

    unique={}
    for r in rows:
        key=(r.source,r.battle_id)
        if key in unique and r != unique[key]:
            raise ValueError("Conflicting duplicate team record")
        unique[key]=r

    lead_rows=[]
    positive=[]
    excluded_partial=0
    ruled_out_by_observed_slots=0
    for row in unique.values():
        if row.observed_date is None:
            continue
        age=(as_of-row.observed_date).days
        if (row.format_id,row.league,row.source_kind,row.opponent_lead) != (
                format_id,league,source_kind,lead):
            continue
        if not 0<=age<=max_age_days:
            continue
        if (rating_min is not None or rating_max is not None) and row.rating is None:
            continue
        if rating_min is not None and row.rating<rating_min:
            continue
        if rating_max is not None and row.rating>rating_max:
            continue
        lead_rows.append(row)
        known=[x for x in row.opponent_backline if x is not None]
        missing=_missing_reveals(revealed_backline,known)
        if missing==0:
            positive.append(row)
        elif missing<=2-len(known):
            # Only genuinely available unseen slots can explain missing reveals.
            excluded_partial+=1
        else:
            # The observed members leave too few unobserved slots for this query.
            ruled_out_by_observed_slots+=1

    complete=[r for r in positive if all(x is not None for x in r.opponent_backline)]
    partial=[r for r in positive if any(x is None for x in r.opponent_backline)]
    censored=len(partial)
    counts=Counter(tuple(sorted(r.opponent_backline)) for r in complete)
    total=len(positive)
    candidates=[]
    for team,count in sorted(counts.items(),key=lambda kv:(-kv[1],kv[0]))[:top_n]:
        # A partially seen battle can contribute to the upper bound for THIS
        # pair only when every observed member fits that pair (with multiplicity).
        # All censored rows count toward the denominator and coverage, but a
        # known incompatible member cannot possibly become the requested pair.
        compatible=sum(
            _missing_reveals(
                [member for member in r.opponent_backline if member is not None],
                team,
            ) == 0
            for r in partial
        )
        candidates.append({
            "unordered_backline":list(team),
            "fully_observed_battles":count,
            "compatible_censored_battles":compatible,
            "incompatible_censored_battles":censored-compatible,
            "share_among_complete_observations":count/len(complete),
            "observed_sample_lower_bound":count/total if total else 0,
            "permissive_upper_bound":(count+compatible)/total if total else 1,
        })
    coverage=len(complete)/total if total else 0
    status=("exploratory_observed_cooccurrences" if
            total>=min_relevant_battles and len(complete)>=min_complete_battles
            and coverage>=min_complete_fraction else "insufficient_evidence")
    return {
        "status":status,
        "format_id":format_id,"league":league,"source_kind":source_kind,
        "lead":lead,"revealed_backline":list(revealed_backline),
        "battles_with_lead":len(lead_rows),
        "positive_reveal_matches":total,
        "partial_cases_excluded_as_unknown":excluded_partial,
        "observations_incompatible_with_reveal":ruled_out_by_observed_slots,
        "complete_backlines":len(complete),
        "censored_matched_backlines":censored,
        "complete_reveal_coverage":coverage,
        "candidate_cooccurrences":candidates,
        "warning":("Observed complete-team frequencies are subject to reveal/survivorship "
                   "and source-selection bias. Candidate-specific bounds exclude "
                   "censored records whose observed members contradict that pair; "
                   "they are descriptive logical ranges, not calibrated probabilities. "
                   "Unseen slots never count as absences without incompatible "
                   "positively observed members."),
    }

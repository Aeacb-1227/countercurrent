"""Opt-in *observational* feedback, never implicit causal labels.

Acceptance/rejection is a user decision, not an outcome. Different opponent
battles cannot tell us what WOULD have happened after the alternate team edit.
No ingestion, storage, private data upload, or automatic training here.
"""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date

ACTIONS = frozenset({"accepted", "rejected", "modified"})
RESULTS = frozenset({"win","loss","tie"})
PROVENANCE = frozenset({"firsthand","self_report","tournament",
                        "crowdsourced","published_footage"})


@dataclass(frozen=True)
class AdviceOutcome:
    advice_id: str
    source: str
    battle_id: str
    observed_date: date
    format_id: str
    decision: str
    result: str
    team_fingerprint: str
    source_kind: str
    rating: int | None = None
    evidence_ref: str = ""
    consent_for_model_training: bool = False

    def __post_init__(self):
        for name in ("advice_id","source","battle_id","format_id",
                     "team_fingerprint"):
            if not isinstance(getattr(self,name),str) or not getattr(self,name).strip():
                raise ValueError("Missing feedback identity or played-team fingerprint")
        if type(self.observed_date) is not date or self.decision not in ACTIONS or self.result not in RESULTS:
            raise ValueError("Invalid observed decision, result or calendar date")
        if self.source_kind not in PROVENANCE or (
                self.rating is not None and (type(self.rating) is not int or
                                             not 0 <= self.rating <= 5000)):
            raise ValueError("Invalid feedback provenance or rating")
        if type(self.consent_for_model_training) is not bool:
            raise ValueError("Model-training consent must be explicitly boolean")
        if not isinstance(self.evidence_ref,str):
            raise ValueError("Evidence reference must be a string")

    @property
    def battle_key(self):
        return self.source,self.battle_id


def feedback_review(rows, *, advice_id: str, format_id: str) -> dict:
    """Separate accepted/rejected outcomes; never report causal uplift.

    Recording an accept/reject decision is NOT automatic authorization to
    learn from personal battle data. A later training pipeline must separately
    pass local vault integrity, provenance, scope and consent checks.
    """
    if not isinstance(advice_id,str) or not advice_id.strip() or (
            not isinstance(format_id,str) or not format_id.strip()):
        raise ValueError("Advice and format required")
    unique = {}
    battle_facts = {}
    for r in rows:
        if not isinstance(r, AdviceOutcome):
            raise ValueError("Feedback must contain validated AdviceOutcome records")
        # A single played battle may inform several different suggestions.
        key = (r.advice_id, *r.battle_key)
        if key in unique and unique[key] != r:
            raise ValueError("Conflicting feedback for the same advice and battle")
        # The actual result/team/format of that shared battle cannot differ.
        facts = (r.observed_date, r.format_id, r.result,
                 r.team_fingerprint, r.source_kind, r.rating)
        if r.battle_key in battle_facts and battle_facts[r.battle_key] != facts:
            raise ValueError("Conflicting underlying battle facts across advice")
        battle_facts[r.battle_key] = facts
        unique[key] = r
    selected = [r for r in unique.values()
                if r.advice_id == advice_id and r.format_id == format_id]
    outcomes = {}
    for choice in sorted(ACTIONS):
        group=[r for r in selected if r.decision == choice]
        counts={label:sum(r.result==label for r in group) for label in sorted(RESULTS)}
        outcomes[choice]={"battles":len(group),"results":counts,
                          "observed_win_share":(
                              counts["win"]/len(group) if group else None)}
    return {
        "status":"observational_feedback_only_not_causal_or_calibrated",
        "advice_id":advice_id,"format_id":format_id,
        "outcomes_by_decision":outcomes,
        "training_authorized_here":False,
        "automatic_model_update":False,
        "causal_uplift":None,
        "warning":("Accepting, rejecting, or modifying advice is not an outcome "
                   "comparison under matched opponents, execution, rating and "
                   "time. Higher observed win share does not prove the advice "
                   "was bad or good; investigate bias and validate on future "
                   "independent battles before updating models."),
    }

"""Conservative behavioral baseline for *observed* throw/hold and switch/stay.

This is a source-specific calibrated-measurement scaffold, NOT a universal
opponent simulator. The model only handles verified legal opportunities.
"""
from __future__ import annotations
from collections import defaultdict
from math import log

from .action_evidence import CHOICES
from .decision_evidence import chronological_split, InsufficientTemporalSeparation


def _scope(events):
    scopes = {(x.format_id,x.league,x.source_kind,x.role,x.kind) for x in events}
    if len(scopes) > 1:
        raise ValueError("Cannot pool formats, source kinds, roles, or decisions")
    return next(iter(scopes)) if scopes else None


def _deduplicate(rows):
    by_event = {}
    for row in rows:
        if row.key in by_event and by_event[row.key] != row:
            raise ValueError("Conflicting duplicate human decision")
        by_event[row.key] = row
    return tuple(by_event.values())


def _battle_weighted(rows):
    by_battle = defaultdict(list)
    for r in rows:
        by_battle[r.battle_key].append(r)
    return [(e, 1/len(group)) for group in by_battle.values() for e in group]


def _rate(events, chosen, prior_strength=4.0):
    weighted = _battle_weighted(events)
    size = sum(weight for _,weight in weighted)
    hits = sum(weight for record, weight in weighted if record.action == chosen)
    return ((hits+prior_strength/2)/(size+prior_strength) if size else .5,
            size, len({row.battle_key for row,_ in weighted}))


class ActionBaseline:
    """Exact matching first, conditional fallback later, abstention on few battles."""

    def __init__(self, training, *, detailed_min=20, coarse_min=30,
                 overall_min=45):
        self.training = _deduplicate(training)
        self.scope = _scope(self.training)
        if any(type(n) is not int or n < 2 for n in
               (detailed_min, coarse_min, overall_min)):
            raise ValueError("Action support thresholds must be integer counts of at least two battles")
        self.detailed_min = detailed_min
        self.coarse_min = coarse_min
        self.overall_min = overall_min

    def predict(self, target):
        if self.scope is None or self.scope != _scope((target,)):
            return {"status":"insufficient_evidence","probabilities":None,
                    "reason":"untrained_scope_or_missing_evidence"}
        context=(target.actor_species,target.opposing_species,
                 target.actor_shields,target.opposing_shields,
                 target.publicly_revealed_opponent)
        detailed=[r for r in self.training if
                  (r.actor_species,r.opposing_species,r.actor_shields,
                   r.opposing_shields,r.publicly_revealed_opponent)==context]
        _,_,count=_rate(detailed,next(iter(CHOICES[target.kind])))
        selected=None
        if count >= self.detailed_min:
            selected=detailed
            level="exact_public_context"
        else:
            coarse=[r for r in self.training if
                    (r.actor_shields,r.opposing_shields)==
                    (target.actor_shields,target.opposing_shields)]
            _,_,count=_rate(coarse,next(iter(CHOICES[target.kind])))
            if count>=self.coarse_min:
                selected=coarse
                level="shield_context"
            else:
                _,_,count=_rate(self.training,next(iter(CHOICES[target.kind])))
                if count>=self.overall_min:
                    selected=self.training
                    level="source_baseline"
        if selected is None:
            return {"status":"insufficient_evidence","probabilities":None,
                    "distinct_battles":count,"reason":"not_enough_independent_battles"}
        actions=sorted(CHOICES[target.kind])
        prob,size,n=_rate(selected,actions[0])
        return {"status":"exploratory","probabilities":{actions[0]:prob,actions[1]:1-prob},
                "support_effective_battles":size,
                "distinct_battles":n,"level":level,
                "warning":"Observed sample only; not proven population behavior."}


def evaluate_actions(events, *, min_train=45, min_test=12):
    """Battle-separated, forward-in-time held-out evaluation, scoped by caller."""
    if any(type(n) is not int or n < 2 for n in (min_train, min_test)):
        raise ValueError("Action evaluation thresholds must be integer counts of at least two battles")
    events=_deduplicate(events)
    scope=_scope(events)
    if scope is None or len({e.battle_key for e in events})<2:
        return {"status":"insufficient_evidence", "reason":"not_enough_battles"}
    try:
        train,test=chronological_split(events)
    except InsufficientTemporalSeparation:
        return {"status":"insufficient_evidence",
                "reason":"no_strictly_later_holdout_date",
                "battles":len({e.battle_key for e in events})}
    train_n=len({e.battle_key for e in train})
    test_n=len({e.battle_key for e in test})
    if train_n<min_train or test_n<min_test:
        return {"status":"insufficient_evidence","train_battles":train_n,
                "test_battles":test_n}
    model=ActionBaseline(train)
    action=sorted(CHOICES[scope[-1]])[0]
    baseline,_,_=_rate(train,action)
    # Equal influence for each held-out battle even if footage includes more events.
    sums={"model_brier":0.0,"baseline_brier":0.0,
          "model_log_loss":0.0,"baseline_log_loss":0.0}
    levels=defaultdict(int)
    total=0.0
    for row,weight in _battle_weighted(test):
        pred=model.predict(row)
        if pred["probabilities"] is None:
            return {"status":"insufficient_evidence","reason":"test_prediction_abstained",
                    "train_battles":train_n,"test_battles":test_n}
        levels[pred["level"]]+=1
        y=1 if row.action==action else 0
        pm=max(1e-9,min(1-1e-9,pred["probabilities"][action]))
        pb=max(1e-9,min(1-1e-9,baseline))
        for prefix,p in (("model",pm),("baseline",pb)):
            sums[prefix+"_brier"]+=weight*(p-y)**2
            sums[prefix+"_log_loss"]-=weight*(y*log(p)+(1-y)*log(1-p))
        total+=weight
    results={k:v/total for k,v in sums.items()}
    return {"status":"evaluated_on_held_out_sample",
            "decision_kind":scope[-1], "train_battles":train_n,
            "test_battles":test_n, "test_events":len(test),
            "baseline_probability":baseline,
            **results,
            "model_beats_baseline":results["model_brier"]<results["baseline_brier"],
            "prediction_backoff_levels":dict(levels),
            "warning":"Within-source evaluation only; not independent validation of human GBL predictions."}

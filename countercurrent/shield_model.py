"""Conservative empirical shield behavior model with honest abstention.

An unscripted observed choice is evidence of how THAT PLAYER acted in THAT
situation. Neither counts nor held-out scores establish global GBL frequencies.
"""
from __future__ import annotations
from collections import defaultdict
from math import log

from .decision_evidence import chronological_split, InsufficientTemporalSeparation


def _event_scope(row):
    return row.format_id, row.league, row.source_kind, row.role


def _scope(rows):
    scopes = {_event_scope(row) for row in rows}
    if len(scopes) > 1:
        raise ValueError("Cannot pool different cups, leagues, source kinds or actor roles")
    return next(iter(scopes)) if scopes else None


def _deduplicate(rows):
    """Treat repeated uploads of an event as one decision; reject label conflicts.

    This is event-ID deduplication, NOT cross-uploader identification of the
    same real battle. The latter remains a separate validation requirement.
    """
    seen = {}
    for row in rows:
        if row.key in seen and seen[row.key] != row:
            raise ValueError("Conflicting duplicate shield decision")
        seen[row.key] = row
    return tuple(seen.values())


def _weighted(rows):
    """Give each observed battle at most one unit of sample weight."""
    battles = defaultdict(list)
    for x in rows:
        battles[x.battle_key].append(x)
    return [(e, 1 / len(values)) for values in battles.values() for e in values]


def _prior(rows, *, prior=2.0):
    weighted = _weighted(rows)
    trials = sum(w for _, w in weighted)
    shield = sum(w for e, w in weighted if e.action == "shield")
    return ((shield + prior)/(trials + 2*prior) if trials else .5,
            trials, len({e.battle_key for e,_ in weighted}))


class EmpiricalShieldModel:
    def __init__(self, events, *, min_pair_battles=15, min_shield_count_battles=20,
                 min_global_battles=30):
        self.events = _deduplicate(events)
        self.scope = _scope(self.events)
        for threshold in (min_pair_battles, min_shield_count_battles,
                          min_global_battles):
            if type(threshold) is not int or threshold < 2:
                raise ValueError("Shield support thresholds must be at least two battles")
        self.min_pair_battles = min_pair_battles
        self.min_shield_count_battles = min_shield_count_battles
        self.min_global_battles = min_global_battles

    def predict(self, event):
        """Estimate with explicit backoff. No guessed probability if unsupported."""
        if self.scope is not None and _event_scope(event) != self.scope:
            return {"status":"insufficient_evidence","probability":None,
                    "support":0, "reason":"outside_trained_format_or_source"}
        if not self.events:
            return {"status": "insufficient_evidence", "probability": None, "support": 0}
        group = [x for x in self.events if
                 x.defender == event.defender and x.attacker == event.attacker
                 and x.shields_available == event.shields_available
                 and x.previous_attacks_seen == event.previous_attacks_seen]
        _,_,distinct = _prior(group)
        if distinct >= self.min_pair_battles:
            p, n, _ = _prior(group)
            return {"status": "exploratory", "probability":p,
                    "support":n, "level":"matched_pair_and_reveals",
                    "distinct_battles":distinct}
        group = [x for x in self.events if x.shields_available == event.shields_available]
        p,n,distinct = _prior(group)
        if distinct >= self.min_shield_count_battles:
            return {"status":"exploratory", "probability":p, "support":n,
                    "level":"same_shield_count", "distinct_battles":distinct}
        p,n,distinct = _prior(self.events)
        if distinct >= self.min_global_battles:
            return {"status":"exploratory", "probability":p, "support":n,
                    "level":"source_baseline", "distinct_battles":distinct}
        return {"status":"insufficient_evidence","probability":None,
                "support":n,"distinct_battles":distinct}

def _score(p, y):
    p=max(1e-9,min(1-1e-9,p))
    return (p-y)**2, -(y*log(p)+(1-y)*log(1-p))


def evaluate_temporally(events, *, min_train_battles=30, min_test_battles=10):
    """Held-out Brier/log-loss versus pre-split baseline; no data leakage.

    Caller MUST have filtered to a common format, date range, rating band,
    source_kind and actor before evaluation. Returns no claimed calibration
    when tests or model evidence are too sparse.
    """
    if any(type(n) is not int or n < 2 for n in
           (min_train_battles, min_test_battles)):
        raise ValueError("Shield evaluation thresholds must be integer counts of at least two battles")
    events = _deduplicate(events)
    _scope(events)
    if len({e.battle_key for e in events}) < 2:
        return {"status":"insufficient_evidence","reason":"not_enough_battles"}
    try:
        train,test=chronological_split(events)
    except InsufficientTemporalSeparation:
        return {"status":"insufficient_evidence",
                "reason":"no_strictly_later_holdout_date",
                "battles":len({e.battle_key for e in events})}
    n_train=len({x.battle_key for x in train})
    n_test=len({x.battle_key for x in test})
    if n_train < min_train_battles or n_test < min_test_battles:
        return {"status":"insufficient_evidence",
                "train_battles":n_train,"test_battles":n_test,
                "warning":"No calibrated opponent behavior model from this sample."}
    model=EmpiricalShieldModel(train)
    baseline,_,_=_prior(train)
    model_scores=[]
    baseline_scores=[]
    levels=defaultdict(int)
    for e, weight in _weighted(test):
        prediction=model.predict(e)
        if prediction["probability"] is None:
            return {"status":"insufficient_evidence",
                    "train_battles":n_train,"test_battles":n_test,
                    "warning":"Prediction abstained for held-out contexts."}
        levels[prediction["level"]] += 1
        y=int(e.action=="shield")
        model_scores.append((*_score(prediction["probability"],y), weight))
        baseline_scores.append((*_score(baseline,y), weight))
    # Every battle, not every action prompt, contributes one unit of weight.
    avg=lambda xs,idx: sum(x[idx]*x[2] for x in xs)/sum(x[2] for x in xs)
    return {
        "status":"evaluated_on_held_out_sample",
        "train_battles":n_train,"test_battles":n_test,
        "test_decisions":len(test),
        "model_brier":avg(model_scores,0),
        "baseline_brier":avg(baseline_scores,0),
        "model_log_loss":avg(model_scores,1),
        "baseline_log_loss":avg(baseline_scores,1),
        "model_beats_baseline_on_brier":avg(model_scores,0) < avg(baseline_scores,0),
        "prediction_backoff_levels":dict(levels),
        "warning":("Out-of-sample within this observational source only. "
                   "Not proof of population calibration, causal bait value, or expected wins."),
    }

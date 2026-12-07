"""Observed charged move cast-mix baseline, not an opponent bait oracle."""
from __future__ import annotations
from collections import defaultdict
from math import log

from .decision_evidence import chronological_split, InsufficientTemporalSeparation
from .move_cast_evidence import validate_casts_against_catalog


def _dedup(records):
    seen={}
    for r in records:
        if r.key in seen and seen[r.key]!=r:
            raise ValueError("Conflicting duplicate cast")
        seen[r.key]=r
    return tuple(seen.values())


def _scope(rows):
    scopes={(r.context.format_id,r.context.league,r.context.source_kind,
             r.context.role,r.context.actor_species) for r in rows}
    if len(scopes)>1:
        raise ValueError("Mixed format, source, role or species in cast model")
    return next(iter(scopes)) if scopes else None


def _weighted(rows):
    groups=defaultdict(list)
    for r in rows:
        groups[r.battle_key].append(r)
    return [(r,1/len(g)) for g in groups.values() for r in g]


def _mix(rows, moves, strength=4.0):
    """Smoothed probability across *source moves*, not specimen's actual two."""
    weighted=_weighted(rows)
    n=sum(weight for _,weight in weighted)
    counts={m:strength/len(moves) for m in moves}
    for r,weight in weighted:
        counts[r.cast_move]+=weight
    return {m:counts[m]/(n+strength) for m in moves}, n, len({r.battle_key for r,_ in weighted})


def _condition(distribution, possible):
    if len(possible) == len(distribution):
        return distribution
    total = sum(distribution[move] for move in possible)
    return {move: distribution[move] / total for move in possible}


class CastMixBaseline:
    def __init__(self, records, catalog, *, min_context_battles=20,
                 min_species_battles=35):
        if any(type(n) is not int or n < 2 for n in
               (min_context_battles, min_species_battles)):
            raise ValueError("Cast support thresholds must be integer counts of at least two battles")
        self.records=_dedup(records)
        self.scope=_scope(self.records)
        validate_casts_against_catalog(self.records,catalog)
        self.catalog=catalog
        self.min_context_battles=min_context_battles
        self.min_species_battles=min_species_battles

    def predict(self, context):
        scope=(context.format_id,context.league,context.source_kind,
               context.role,context.actor_species)
        if self.scope is None or scope!=self.scope:
            return {"status":"insufficient_evidence","probabilities":None,
                    "reason":"out_of_scope"}
        p=self.catalog.species.get(context.actor_species)
        if p is None:
            return {"status":"insufficient_evidence","probabilities":None,
                    "reason":"not_in_pinned_catalog"}
        moves=tuple(sorted(set(p["chargedMoves"])))
        if len(moves)<2:
            return {"status":"insufficient_evidence","probabilities":None,
                    "reason":"no_meaningful_charge_choice"}
        revealed = set(context.previously_revealed_casts)
        if not revealed <= set(moves) or len(revealed) > 2:
            return {"status":"insufficient_evidence","probabilities":None,
                    "reason":"conflicting_revealed_charges"}
        possible = tuple(move for move in moves if len(revealed) < 2 or move in revealed)
        group=[r for r in self.records if
               r.context.facing_species==context.facing_species and
               r.context.previously_revealed_casts==context.previously_revealed_casts and
               r.context.actor_shields==context.actor_shields and
               r.context.opposing_shields==context.opposing_shields]
        _,_,n=_mix(group,moves)
        if n>=self.min_context_battles:
            picked,level=group,"public_context"
        elif len({r.battle_key for r in self.records})>=self.min_species_battles:
            picked,level=self.records,"same_species_source"
        else:
            return {"status":"insufficient_evidence","probabilities":None,
                    "distinct_battles":len({r.battle_key for r in self.records})}
        probabilities,effective_n,support=_mix(picked,moves)
        return {"status":"exploratory_cast_frequencies",
                "probabilities":_condition(probabilities, possible), "support_effective_battles":effective_n,
                "distinct_battles":support,"level":level,
                "warning":("Distribution of observed cast labels, NOT equipped charged "
                           "movesets, intended bait rate, or field-validated predictions.")}


def evaluate_casts(records, catalog, *, min_train=35,min_test=12):
    if any(type(n) is not int or n < 2 for n in (min_train, min_test)):
        raise ValueError("Cast evaluation thresholds must be integer counts of at least two battles")
    records=_dedup(records)
    scope=_scope(records)
    if scope is None or len({r.battle_key for r in records})<2:
        return {"status":"insufficient_evidence"}
    validate_casts_against_catalog(records,catalog)
    try:
        train,test=chronological_split(records)
    except InsufficientTemporalSeparation:
        return {"status":"insufficient_evidence",
                "reason":"no_strictly_later_holdout_date",
                "battles":len({r.battle_key for r in records})}
    ntrain=len({r.battle_key for r in train})
    ntest=len({r.battle_key for r in test})
    if ntrain<min_train or ntest<min_test:
        return {"status":"insufficient_evidence","train_battles":ntrain,"test_battles":ntest}
    model=CastMixBaseline(train,catalog)
    moves=tuple(sorted(set(catalog.species[scope[-1]]["chargedMoves"])))
    base,_,_=_mix(train,moves)
    losses={"model":0.0,"baseline":0.0}
    coverage=0
    total=0.0
    for r,weight in _weighted(test):
        prediction=model.predict(r.context)
        if prediction["probabilities"] is None:
            return {"status":"insufficient_evidence","reason":"holdout_prediction_abstained",
                    "train_battles":ntrain,"test_battles":ntest}
        coverage+=1
        cast_mix = prediction["probabilities"]
        for label,distribution in (("model", cast_mix), ("baseline", _condition(base, cast_mix))):
            losses[label]+=-weight*log(max(1e-12,distribution[r.cast_move]))
        total+=weight
    return {"status":"evaluated_on_held_out_sample",
            "train_battles":ntrain,"test_battles":ntest,"test_casts":coverage,
            "model_log_loss":losses["model"]/total,
            "baseline_log_loss":losses["baseline"]/total,
            "model_beats_baseline":losses["model"]<losses["baseline"],
            "warning":"Observed cast-mix log loss only; source and reveal-selection bias remain."}

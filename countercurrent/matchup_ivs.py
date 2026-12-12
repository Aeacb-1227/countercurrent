"""Evidence-labeled IV breakpoint, bulkpoint, HP and CMP comparisons.

Scans every CP-eligible focal spread, including high-attack and non-stat-product
spreads. Opponent IVs are explicit representative *scenarios*, NOT prevalence
or a claim that high rank PvP IVs are normally used.

The isolated-mechanics comparison uses the research ordinary-damage formula
at neutral stages, no shields, no energy, and no special mechanic. It cannot
establish a full battle win rate.
"""
from __future__ import annotations
from dataclasses import asdict, dataclass
from itertools import product
from math import ceil

from .catalog import BattleStats, Catalog, battle_stats, best_legal_level, load_reference_cpm
from research_engine.battle_state_core import Combatant, Move, ordinary_damage


def serialize_stats(stats: BattleStats) -> dict:
    payload=asdict(stats)
    payload["stat_product"]=stats.stat_product
    return payload


@dataclass(frozen=True)
class OpponentScenario:
    species_id: str
    profile: str
    stats: BattleStats


def all_spreads(p, cpms, cap=1500, max_level=50.0,
                min_ivs=(0, 0, 0), min_level=None, stat_cache=None):
    if stat_cache is not None:
        from .stat_precompute import cached_legal_spreads
        part, _ = stat_cache.get_or_compute(p, cpms, cp_cap=cap,
                                            max_level=max_level)
        return cached_legal_spreads(part, p, cpms, cp_cap=cap,
                                    max_level=max_level, min_ivs=min_ivs,
                                    min_level=min_level)
    results=[]
    for ivs in product(*(range(v,16) for v in min_ivs)):
        result=best_legal_level(p,ivs,cpms,cp_cap=cap,
                                max_level=max_level,min_level=min_level)
        if result is not None:
            results.append(result)
    return tuple(results)


def opponent_scenarios(p, cpms, *, cap=1500, max_level=50., min_ivs=(0,0,0),
                       stat_cache=None, attack_bands=0):
    spreads=all_spreads(p,cpms,cap,max_level,min_ivs,
                        stat_cache=stat_cache)
    if not spreads:
        return ()
    chosen=[
        ("best_stat_product",max(spreads,key=lambda x:(x.stat_product,x.defense,x.hp))),
        ("max_attack",max(spreads,key=lambda x:(x.attack,x.stat_product))),
        ("max_defense",max(spreads,key=lambda x:(x.defense,x.hp,x.stat_product))),
        ("max_hp",max(spreads,key=lambda x:(x.hp,x.defense,x.stat_product))),
        ("max_bulk",max(spreads,key=lambda x:(x.defense*x.hp,x.stat_product))),
    ]
    if attack_bands:
        by_attack = sorted(spreads, key=lambda stats: stats.attack)
        for band in range(attack_bands):
            start = len(by_attack) * band // attack_bands
            end = len(by_attack) * (band + 1) // attack_bands
            if start < end:
                stats = max(by_attack[start:end], key=lambda item: item.stat_product)
                chosen.append((f"attack_band_{band + 1}", stats))
    key="cp1500" if cap==1500 else "cp2500" if cap==2500 else None
    ref=p.get("defaultIVs",{}).get(key) if key else None
    if (ref and len(ref)==4
            and ref[0]>=p.get("levelFloor",1) and ref[0]<=max_level
            and all(type(v) is int and bound <= v <= 15
                    for v,bound in zip(ref[1:],min_ivs))):
        # Published reference spreads are examples, not exceptions to the
        # caller's explicit opponent-IV acquisition floor.
        s=battle_stats(p,tuple(ref[1:]),ref[0],cpms)
        if s.cp<=cap:
            chosen.append(("published_reference",s))
    return tuple(OpponentScenario(p["speciesId"],name,stats) for name,stats in chosen)


def _shadow_status(species, override):
    if override is not None and type(override) is not bool:
        raise ValueError("Shadow override must be an explicit boolean or None for source metadata")
    return "shadow" in species.get("tags", ()) if override is None else override


def _fighter(species, stats, *, shadow=None):
    return Combatant(species_id=species["speciesId"],
                     types=tuple(species["types"]),
                     attack=stats.attack,defense=stats.defense,
                     hp=stats.hp,max_hp=stats.hp,shadow=_shadow_status(species, shadow))


def _move(catalog, identifier):
    record=catalog.moves[identifier]
    move=Move.from_gm(record)
    if move.damage_method or move.is_mega_move or move.power<=0:
        raise ValueError("Unsupported special or non-damaging attack: "+identifier)
    return move


def static_matchup(focal, focal_species, rival, rival_species, *,
                   catalog, focal_fast, opponent_fast,
                   focal_shadow=None, opponent_shadow=None):
    """Returns only deterministic single-hit metrics. No win/lose simulation."""
    a=_fighter(focal_species,focal,shadow=focal_shadow)
    b=_fighter(rival_species,rival,shadow=opponent_shadow)
    f=_move(catalog,focal_fast)
    o=_move(catalog,opponent_fast)
    if focal_fast not in focal_species["fastMoves"] or opponent_fast not in rival_species["fastMoves"]:
        raise ValueError("A fast move isn't in the species' pinned fast-move pool")
    out=ordinary_damage(a,b,f)
    inc=ordinary_damage(b,a,o)
    return {"outgoing_fast_damage":out,"incoming_fast_damage":inc,
            "fast_hits_to_faint_opponent":ceil(rival.hp/out),
            "fast_hits_to_faint_self":ceil(focal.hp/inc),
            "cmp":1 if focal.attack>rival.attack else -1 if focal.attack<rival.attack else 0,
            "focal_attack":focal.attack,
            "opponent_attack":rival.attack,
            "focal_shadow":a.shadow,"opponent_shadow":b.shadow,
            "shadow_status_basis":{"focal":"source_metadata" if focal_shadow is None else "explicit_override",
                                   "opponent":"source_metadata" if opponent_shadow is None else "explicit_override"}}


def compare_ivs(catalog: Catalog, focal_id: str, *, opponents: tuple[str,...]=(),
                cp_cap=1500,max_level=50.,min_ivs=(0,0,0),
                opponent_min_ivs=(0,0,0),focal_fast=None,
                opponent_fast: dict[str,str] | None=None,
                selected_ivs: tuple[tuple[int,int,int],...]=(),
                opponent_ivs: dict[str,tuple[int,int,int]] | None=None,
                top_n=12,focal_shadow=None,opponent_shadow=None,
                stat_cache=None):
    """Contrast all feasible IVs against mirror + specified named opponents.

    Selection reports distinct objective leaders and one-point threshold
    improvements relative to the best stat-product spread. It is deliberately
    NOT a weighted win-rate objective or team recommendation.
    """
    if focal_id not in catalog.species:
        raise ValueError("Unknown focal species "+focal_id)
    if not isinstance(top_n,int) or not 1<=top_n<=200:
        raise ValueError("top_n must be within 1..200")
    if len(opponents)>25:
        raise ValueError("At most 25 named opponent species per comparison")
    cpms=load_reference_cpm()
    focal_species=catalog.species[focal_id]
    focal_pool=focal_species["fastMoves"]
    if not focal_pool:
        raise ValueError("Focal species has no source fast moves")
    fast=focal_fast or focal_pool[0]
    if fast not in focal_pool:
        raise ValueError("Invalid focal fast move")
    _move(catalog,fast)
    choices={focal_id:focal_species}
    for other in opponents:
        if other not in catalog.species:
            raise ValueError("Unknown opponent species "+other)
        choices[other]=catalog.species[other]
    opponent_fast=opponent_fast or {}
    opponent_ivs=opponent_ivs or {}
    if set(opponent_fast)-set(choices):
        raise ValueError("Opponent Fast Attack given without a corresponding named opponent")
    if set(opponent_ivs)-set(choices):
        raise ValueError("Opponent IV given without a corresponding named opponent")
    spreads=all_spreads(focal_species,cpms,cp_cap,max_level,min_ivs,
                        stat_cache=stat_cache)
    if not spreads:
        raise ValueError("No feasible focal spreads under the stated constraints")
    best=max(spreads,key=lambda x:(x.stat_product,x.defense,x.hp))
    tasks=[]
    skipped=[]
    for other,p in choices.items():
        move_id=opponent_fast.get(other, (p.get("fastMoves") or [None])[0])
        if move_id is None or move_id not in p["fastMoves"]:
            raise ValueError("Invalid opponent fast move for "+other)
        try:
            _move(catalog,move_id)
        except ValueError as err:
            skipped.append({"species_id":other,"reason":str(err)})
            continue
        scenarios=list(opponent_scenarios(p,cpms,cap=cp_cap,max_level=max_level,
                                              min_ivs=opponent_min_ivs,
                                              stat_cache=stat_cache))
        if other in opponent_ivs:
            if any(iv < minimum for iv,minimum in
                   zip(opponent_ivs[other],opponent_min_ivs)):
                raise ValueError("Explicit opponent IV is below the specified opponent IV floor: "+other)
            exact=best_legal_level(p,opponent_ivs[other],cpms,
                                   cp_cap=cp_cap,max_level=max_level)
            if exact is None:
                raise ValueError("Specified opponent IV cannot enter requested CP cap: "+other)
            scenarios.append(OpponentScenario(other,"explicit_opponent_iv",exact))
        for scenario in scenarios:
            tasks.append((other,move_id,scenario,p))
    if not tasks:
        raise ValueError("No ordinary fast-move comparisons are supported")
    def scenario_key(other,scenario):
        return other+":"+scenario.profile

    baseline={}
    for other,move_id,scen,p in tasks:
        key=scenario_key(other,scen)
        baseline[key]=static_matchup(best,focal_species,scen.stats,p,catalog=catalog,
                             focal_fast=fast,opponent_fast=move_id,
                             focal_shadow=focal_shadow,opponent_shadow=opponent_shadow)

    leaders={}
    def add_leader(reason,s,details):
        old=leaders.get(reason)
        if old is None or (s.stat_product,s.defense,s.hp)>(
                old[0].stat_product,old[0].defense,old[0].hp):
            leaders[reason]=(s,details)
    add_leader("max_stat_product",best,{})
    add_leader("max_attack",max(spreads,key=lambda x:(x.attack,x.stat_product)),{})
    add_leader("max_defense",max(spreads,key=lambda x:(x.defense,x.stat_product)),{})
    add_leader("max_hp",max(spreads,key=lambda x:(x.hp,x.stat_product)),{})
    add_leader("max_bulk",max(spreads,key=lambda x:(x.defense*x.hp,x.stat_product)),{})
    for wanted in selected_ivs:
        candidate=next((x for x in spreads if x.ivs==tuple(wanted)),None)
        if candidate is None:
            raise ValueError("Selected IVs not feasible under cap/floor: "+str(wanted))
        add_leader("selected_"+"/".join(map(str,wanted)),candidate,{})

    objective_max={}
    outcome_by_spread={}
    for s in spreads:
        gains={}
        for other,move_id,scen,p in tasks:
            key=scenario_key(other,scen)
            metrics=static_matchup(s,focal_species,scen.stats,p,catalog=catalog,
                     focal_fast=fast,opponent_fast=move_id,
                     focal_shadow=focal_shadow,opponent_shadow=opponent_shadow)
            reference=baseline[key]
            # Strictly beneficial discrete changes; don't treat CMP with
            # nonmatching species as a literal imminent tie.
            for label,delta in (
                ("attack_breakpoint",metrics["outgoing_fast_damage"]-reference["outgoing_fast_damage"]),
                ("defense_bulkpoint",reference["incoming_fast_damage"]-metrics["incoming_fast_damage"]),
                ("outgoing_fast_count",reference["fast_hits_to_faint_opponent"]-metrics["fast_hits_to_faint_opponent"]),
                ("survival_fast_count",metrics["fast_hits_to_faint_self"]-reference["fast_hits_to_faint_self"]),
                ("cmp_result_improvement",metrics["cmp"]-reference["cmp"]),
            ):
                if delta>0:
                    gains[key+":"+label]=int(delta)
        outcome_by_spread[s.ivs]=gains
        for reason,val in gains.items():
            old=objective_max.get(reason)
            if old is None or val>old[0] or (val==old[0] and s.stat_product>old[1].stat_product):
                objective_max[reason]=(val,s)
    for reason,(gain,s) in objective_max.items():
        add_leader(reason,s,{"improvement":gain})

    ranked=[]
    unique={}
    for reason,(s,details) in leaders.items():
        record=unique.setdefault(s.ivs,{"stats":s,"reasons":[],"gains":outcome_by_spread[s.ivs]})
        record["reasons"].append(reason)
    for item in unique.values():
        ranked.append({
            "stats":serialize_stats(item["stats"]),
            "relative_stat_product_pct":100*item["stats"].stat_product/best.stat_product,
            "reason_codes":sorted(item["reasons"]),
            "improvements_vs_best_stat_product":item["gains"],
        })
    ranked.sort(key=lambda x:(-len(x["reason_codes"]),
                              -x["stats"]["stat_product"],x["stats"]["ivs"]))
    top=ranked[:top_n]
    # Guaranteed objective leaders matter more than an arbitrary display cap:
    # never conceal high Attack, high Defense, high HP, or user-selected IVs.
    required={"max_stat_product","max_attack","max_defense","max_hp","max_bulk"}
    selected_set={tuple(x) for x in selected_ivs}
    for item in ranked[top_n:]:
        if (required.intersection(item["reason_codes"]) or
                tuple(item["stats"]["ivs"]) in selected_set):
            top.append(item)
    ranks={s.ivs:i for i,s in enumerate(
        sorted(spreads,key=lambda v:(-v.stat_product,-v.attack,-v.defense,-v.hp,v.ivs)),1)}
    for item in top:
        ivs=tuple(item["stats"]["ivs"])
        s=next(v for v in spreads if v.ivs==ivs)
        item["stat_product_rank"]=ranks[ivs]
        item["per_opponent"]=[]
        for other,move_id,scen,p in tasks:
            key=scenario_key(other,scen)
            metric=static_matchup(s,focal_species,scen.stats,p,catalog=catalog,
                                  focal_fast=fast,opponent_fast=move_id,
                                  focal_shadow=focal_shadow,opponent_shadow=opponent_shadow)
            item["per_opponent"].append({
                "scenario":key,"opponent_ivs":scen.stats.ivs,
                "metrics":metric,
                "compared_with_best_stat_product":baseline[key],
            })
    return {
        "focal_species":focal_id,"focal_fast_move":fast,
        "focal_shadow":_shadow_status(focal_species,focal_shadow),
        "shadow_override_assumptions":{"focal":focal_shadow,"opponent":opponent_shadow},
        "pinned_snapshot_timestamp":catalog.raw.get("timestamp"),
        "cp_cap":cp_cap,"max_level":max_level,
        "focal_iv_spreads_checked":len(spreads),
        "opponent_scenarios": [
            {"species_id":other,"profile":scen.profile,
             "ivs":scen.stats.ivs,"level":scen.stats.level,
             "opponent_fast":move_id,
             "baseline":baseline[scenario_key(other,scen)]}
            for other,move_id,scen,p in tasks
        ],
        "skipped_scenarios":skipped,
        "reference_spread":serialize_stats(best),
        "distinct_objective_profiles":len(unique),
        "selected_profiles":top,
        "warning":(
            "Static fast-move damage, HP/faint thresholds and conditional CMP only. "
            "No charge timing, shield policy, hidden IV prevalence, full 3v3 win rate "
            "or reliable IV-build priority is inferred. Higher CMP Attack only matters "
            "if both players actually initiate a charged move on the same turn. "
            "All opponent IV profiles are scenarios, not population frequencies."
        )
    }

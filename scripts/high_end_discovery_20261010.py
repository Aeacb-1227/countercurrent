"""Broader, reproducible *experimental* Great League team search.

Source-wide and focused pools are roster-blind. Released flags are source labels,
not independently verified in-game legality. All opponent cores are hypothetical.
Frozen-policy holdout measures scenario sensitivity, not a real GBL win rate.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from random import Random

from countercurrent.catalog import Catalog
from countercurrent.experiments import experiment_request, source_pool
from countercurrent.validation import evaluate_frozen
from research_engine.pinned_pvpoke_scalars import STAB as PINNED_STAB

OUT = Path("research_output")
SEED = 20261010
FORMAT = "great-mega"

def b(species, fast, charge1, charge2):
    return {"species_id": species, "fast_move": fast,
            "charged_moves": [charge1, charge2]}

# Hypotheses, NOT observations of six complete GBL teams.
M=b("melmetal","THUNDER_SHOCK","DOUBLE_IRON_BASH","DYNAMIC_PUNCH")
J=b("jellicent","HEX","SURF","SHADOW_BALL")
C=b("clodsire","POISON_STING","EARTHQUAKE","STONE_EDGE")
T=b("tinkaton","FAIRY_WIND","GIGATON_HAMMER","BULLDOZE")
F=b("feraligatr","SHADOW_CLAW","HYDRO_CANNON","CRUNCH")
G=b("gastrodon","MUD_SLAP","BODY_SLAM","EARTH_POWER")
B=b("mandibuzz","SNARL","FOUL_PLAY","AERIAL_ACE")
A=b("altaria","DRAGON_BREATH","MOONBLAST","FLAMETHROWER")
Ju=b("jumpluff","FAIRY_WIND","ENERGY_BALL","ACROBATICS")
N=b("ninetales","EMBER","WEATHER_BALL_FIRE","ENERGY_BALL")
Co=b("corviknight","SAND_ATTACK","SKY_ATTACK","PAYBACK")
Q=b("quagsire","MUD_SHOT","AQUA_TAIL","STONE_EDGE")
Ch=b("charjabug","VOLT_SWITCH","X_SCISSOR","DISCHARGE")
Ta=b("talonflame","INCINERATE","FLY","FLAME_CHARGE")
D=b("dunsparce","ROLLOUT","DRILL_RUN","ROCK_SLIDE")
W=b("whimsicott","FAIRY_WIND","GRASS_KNOT","MOONBLAST")
Az=b("azumarill","BUBBLE","ICE_BEAM","PLAY_ROUGH")
Cr=b("cradily","BULLET_SEED","ROCK_SLIDE","GRASS_KNOT")
Tu=b("turtonator","EMBER","BRUTAL_SWING","DRAGON_CLAW")
Ra=b("raikou","THUNDER_SHOCK","WILD_CHARGE","AURA_SPHERE")
S=b("sandaconda","MUD_SHOT","EARTH_POWER","WRAP")
Em=b("empoleon","STEEL_WING","HYDRO_CANNON","DRILL_PECK")
Al=b("altaria","DRAGON_BREATH","SKY_ATTACK","DRAGON_PULSE")
Sn=b("stunfisk","MUD_SHOT","MUD_BOMB","DISCHARGE")
Sk=b("skeledirge","INCINERATE","DISARMING_VOICE","SHADOW_BALL")
Tr=b("trevenant","SHADOW_CLAW","SEED_BOMB","SHADOW_BALL")

BASELINE=[C,J,M]   # Last experiment's best (91.7% on its smaller discovery battery).

# Discovery and holdout cores have no exact ordered-team duplicates.
DISCOVERY=[
    [M,A,Ju],[N,M,C],[T,Co,F],[G,Q,Ch],
    [Ta,J,B],[F,D,W],[Az,Ta,Ju],[Tu,Cr,Ra],
]
HOLDOUT=[
    [Em,Ta,Tr],[G,W,Az],[C,Ch,Ju],[T,B,Q],
    [F,Ra,Co],[Sk,Az,Cr],[D,Em,N],[Sn,B,M],
]

FOCUSED_IDS=[
    "tinkaton","feraligatr","feraligatr_shadow","clodsire",
    "melmetal","jellicent","mandibuzz","gastrodon","quagsire",
    "quagsire_shadow","jumpluff","ninetales","ninetales_shadow",
    "charjabug","corviknight","talonflame","talonflame_shadow",
    "azumarill","cradily","cradily_shadow","turtonator","raikou",
    "sandaconda","cramorant","empoleon","empoleon_shadow",
    "dunsparce","stunfisk","stunfisk_galarian","whimsicott",
    "altaria","altaria_shadow","skeledirge","trevenant",
    "trevenant_shadow","serperior","serperior_shadow","dewgong",
    "lapras","walrein","araquanid","toxapex","golisopod",
    "ferrothorn","gligar","gligar_shadow","miltank","lickilicky",
    "morpeko_full_belly","kingdra","kingdra_shadow","abomasnow",
    "abomasnow_shadow","venusaur","venusaur_shadow","swampert",
    "swampert_shadow","sableye","dragalge","dragalge_shadow",
    "gourgeist","typhlosion","typhlosion_shadow","guzzlord",
    "obstagoon","malamar","samurott","goodra","forretress",
    "drapion","drapion_shadow","emolga","magcargo","starmie",
    "magnezone","magnezone_shadow","greninja","greninja_shadow",
]
MANUAL=[
    [T,G,B],[T,G,Ju],[F,Co,C],[Ta,J,Az],[S,B,Cr],
    [T,B,M],[D,Tr,Az],[Q,M,Ju],[Cr,Ra,Tu],[M,J,Ju],
    [C,Az,Ta],[M,G,Ju],[Co,Q,J],[F,T,B],[C,F,Ta],
    [Az,Cr,M],[S,J,Co],[D,B,Ju],[Em,Tr,T],[Q,Ch,Ju],
    [Cr,C,Ra],[G,T,Co],[S,M,J],[Ta,Az,C],
]
def case(identifier, team):
    return {"id":identifier,"basis":"adversarial","team":team}

def team_key(team):
    # Compare canonical equipped attacks, not cosmetic charged-slot ordering.
    normalized=[{**b,"charged_moves":sorted(b["charged_moves"])} for b in team]
    return json.dumps(normalized, sort_keys=True, separators=(",",":"))

def score_move(catalog, move_id, p):
    m=catalog.moves[move_id]
    power=m.get("power",0) or 0
    energy=m.get("energy",0) or 0
    turns=m.get("turns",1) or 1
    stab = PINNED_STAB if m["type"] in p["types"] else 1
    # 1.4 is a modeled energy weight for this old script's sort, not a Game Master stat.
    return (power*stab/turns + 1.4*m.get("energyGain",0)/turns) if energy==0 else power*stab/energy

def select_loadouts(catalog, groups):
    # Every source-released, modelable Pokédex species remains eligible.
    # Exclude single-charge sets; score move efficiency *within* each species,
    # not PvPoke species ranks, population usage, ownership or personal cost.
    result={}
    for dex, builds in groups.items():
        candidates=[]
        for build in builds:
            p=catalog.species[build.species_id]
            if p.get("released") is not True or len(build.charged_moves)!=2:
                continue
            fast=score_move(catalog,build.fast_move,p)
            charged=sorted((score_move(catalog,m,p) for m in build.charged_moves),reverse=True)
            types={catalog.moves[m]["type"] for m in build.charged_moves}
            score=fast*.15 + sum(charged) + .15*(len(types)>1)
            candidates.append((score,build))
        if candidates:
            candidates.sort(key=lambda x:(-x[0],x[1].species_id,x[1].fast_move,x[1].charged_moves))
            result[dex]=[b.json() for _,b in candidates[:6]]
    return result

def pick(rng, groups, count, excluded, *, focused=False):
    keys=sorted(groups)
    seen={team_key(x) for x in excluded}
    result=[]
    tries=0
    while len(result)<count and tries<count*200:
        tries+=1
        dexes=rng.sample(keys,3)
        team=[rng.choice(groups[k]) for k in dexes]
        rng.shuffle(team)
        key=team_key(team)
        if key not in seen:
            seen.add(key)
            result.append(team)
    if len(result)!=count:
        raise RuntimeError("Unable to fill distinct high-diversity sampled teams")
    return result

def row_summary(row):
    return {
      "team":row["team"],
      "utility_bounds":row["battery_utility_bounds"],
      "robust_lower_bound":row["robust_tested_policy_lower_bound"],
      "selected_discovery_policy":row["best_tested_policy"],
      "resolved":row["resolved_cells"],
      "total":row["total_cells"],
      "unresolved":row["unresolved_reasons"],
      "scenario_bounds":row["scenario_bounds"],
      "team_id":row["team_id"],
    }

def rank_key(row):
    return (-row["robust_tested_policy_lower_bound"],
            -row["battery_utility_bounds"][0], row["team_id"])

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    catalog=Catalog.pinned()
    print("RESEARCH_STAGE load full source, enumerate modelable loadouts",flush=True)
    # Research inventory. select_loadouts applies the released flag afterward.
    all_groups, census=source_pool(catalog, eligibility="source_all")
    allowed=select_loadouts(catalog,all_groups)
    fine_ids={s for s in FOCUSED_IDS if s in catalog.species}
    focus={dex:[b for b in opts if b["species_id"] in fine_ids]
           for dex,opts in allowed.items()}
    focus={dex:opts for dex,opts in focus.items() if opts}
    print("RESEARCH_COVERAGE",json.dumps({
        "source_forms":len(census),"source_modelable_dex":len(all_groups),
        "released_two_charge_eligible_dex":len(allowed),
        "focused_eligible_dex":len(focus),
        "excluded_or_unsupported_forms":sum(not bool(r["modelable_loadouts"]) for r in census),
        "candidate_method":"species_uniform_then_efficiency_screen_within_each_species_only",
        "source_released_is_not_verified_game_legality":True}),flush=True)

    # Exact source check, including manually constructed opponents and hypotheses.
    # Cramorant needs a form-change/state adapter and is not yet modelable.
    from countercurrent.experiments import parse_team, modeled_member
    from countercurrent.catalog import load_reference_cpm
    cpms=load_reference_cpm()
    for trio in [BASELINE,*DISCOVERY,*HOLDOUT,*MANUAL]:
        for member in parse_team(catalog,trio):
            modeled_member(catalog,member,cpms)
    rng_w=Random(SEED)
    rng_f=Random(SEED+19)
    broad=pick(rng_w,allowed,119,[BASELINE])
    selected_manual=[]
    seen={team_key(BASELINE)}
    for team in MANUAL:
        key=team_key(team)
        if key not in seen:
            selected_manual.append(team)
            seen.add(key)
    focused=selected_manual+pick(rng_f,focus,119-len(selected_manual),[BASELINE,*selected_manual])
    requests={
      "source_wide":{"mode":"review","format_id":FORMAT,"team":BASELINE,"alternatives":broad,
                     "max_candidates":120,"search_seed":SEED,
                     "scenarios":[case("discover_"+str(i),t) for i,t in enumerate(DISCOVERY)],
                     "own_policies":["shield_tree_cheap","shield_tree_overfarm"],
                     "opponent_policies":["shield_tree_cheap","shield_tree_expensive"],
                     "seeds":[7],"max_turns":750,"max_battles":10000},
      "focused":{"mode":"review","format_id":FORMAT,"team":BASELINE,"alternatives":focused,
                     "max_candidates":120,"search_seed":SEED,
                     "scenarios":[case("discover_"+str(i),t) for i,t in enumerate(DISCOVERY)],
                     "own_policies":["shield_tree_cheap","shield_tree_overfarm"],
                     "opponent_policies":["shield_tree_cheap","shield_tree_expensive"],
                     "seeds":[7],"max_turns":750,"max_battles":10000},
    }
    disclosures={}
    discovered=[]
    for label, request in requests.items():
        print("RESEARCH_STAGE discovery "+label,flush=True)
        report=experiment_request(catalog,request)
        print("RESEARCH_DISCOVERY_COMPLETE",label,json.dumps({
            "candidates":len(report["results"]),"cells":report["battery_cells"],
            "candidate_method":label,"top":row_summary(report["results"][0])}),flush=True)
        disclosures[label]=report
        discovered.extend((label,r) for r in report["results"] if team_key(r["team"])!=team_key(BASELINE))
    # The policies and candidate finalists are chosen using ONLY discovery.
    ranked=sorted(discovered,key=lambda x:rank_key(x[1]))
    combined_top=[{"pool":s,**row_summary(r)} for s,r in ranked[:20]]
    (OUT/"discovery_top20.json").write_text(json.dumps(combined_top,indent=2)+"\n")
    print("RESEARCH_TOP_DISCOVERY",json.dumps(combined_top[:12]),flush=True)

    holdout_request={
      "format_id":FORMAT,
      "scenarios":[case("holdout_"+str(i),team) for i,team in enumerate(HOLDOUT)],
      "opponent_policies":["shield_tree_cheap","shield_tree_pivot","shield_tree_post_charge_pivot"],
      "seeds":[19,43],"max_turns":750,"max_battles":10000,
    }
    winners={r["team_id"] for _,r in ranked[:10]}
    outcomes=[]
    seen_ids=set()
    for label, report in disclosures.items():
        baseline=next(r for r in report["results"] if team_key(r["team"])==team_key(BASELINE))
        finalists=[r for r in report["results"] if r["team_id"] in winners]
        finalists.append(baseline)
        # Keep frozen trained policies; run no policy selection on test cases.
        slim={**report,"results":finalists}
        print("RESEARCH_STAGE frozen holdout "+label+" teams="+str(len(finalists)),flush=True)
        frozen=evaluate_frozen(catalog,slim,holdout_request)
        for chosen,row in zip(finalists,frozen["results_in_frozen_discovery_order_not_test_ranked"]):
            if chosen["team_id"] in seen_ids:
                continue
            seen_ids.add(chosen["team_id"])
            outcomes.append({
                "pool":label, "team":chosen["team"],"team_id":chosen["team_id"],
                "frozen_policy":chosen["best_tested_policy"],
                "discovery_utility_bounds":chosen["battery_utility_bounds"],
                "discovery_robust_lower_bound":chosen["robust_tested_policy_lower_bound"],
                "holdout_utility_bounds":row["battery_utility_bounds"],
                "holdout_worst_opponent_policy_lower_bound":row["robust_tested_policy_lower_bound"],
                "holdout_scenario_bounds":row["scenario_bounds"],
                "resolved_cells":row["resolved_cells"],"total_cells":row["total_cells"],
                "unresolved_reasons":row["unresolved_reasons"],
            })
        print("RESEARCH_HOLDOUT_COMPLETE "+label,flush=True)
    # Holdout may explain whether discovery winner generalizes; do not
    # retroactively reselect a strategy and call it validated.
    baseline_key=team_key(BASELINE)
    best_discovery=ranked[0]
    source_census={
        "source_forms":len(census),"modelable_species_groups":len(all_groups),
        "two_charge_released_species_groups":len(allowed),
        "focus_species_groups":len(focus),"source_wide_candidates":len(broad),
        "focused_random_candidates":len(focused)-len(selected_manual),
        "focused_manually_structured_candidates":len(selected_manual),
        "source_only_release_flags_not_live_verification":True,
        "candidate_sampling_is_not_exhaustive":True,
        "empirical_usage_prior_or_human_policy_model":False,
        "scenario_teams":len(DISCOVERY),"holdout_teams":len(HOLDOUT),
    }
    (OUT/"coverage.json").write_text(json.dumps(source_census,indent=2)+"\n")
    (OUT/"frozen_holdout.json").write_text(json.dumps(outcomes,indent=2)+"\n")
    print("RESEARCH_FINAL_SUMMARY",json.dumps({
      "coverage":source_census,
      "total_discovery_cells":sum(r["battery_cells"] for r in disclosures.values()),
      "total_holdout_cells":sum(r["total_cells"] for r in outcomes)+
          (0 if len(outcomes)==sum(len([r for r in d["results"] if r["team_id"] in winners])+1 for d in disclosures.values())
           else 0),
      "best_discovery":{"pool":best_discovery[0],**row_summary(best_discovery[1])},
      "frozen_holdout_results":sorted(outcomes,key=lambda r:(-r["discovery_robust_lower_bound"],
                                            -r["discovery_utility_bounds"][0],r["team_id"])),
      "holdout_policy_reselected":False,"in_game_legality_verified":False,
      "eligible_for_strategic_ranking":False,
    }),flush=True)
if __name__=="__main__":
    main()

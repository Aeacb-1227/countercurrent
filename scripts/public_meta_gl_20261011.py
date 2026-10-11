"""Independent 2026-10-11 Great League Mega Edition public-meta stress study.

Only source-documented team *identities* are treated as public observations.
Their move choices remain declared hypotheses; 2026-10-11 public species
frequency does NOT identify current complete-team compositions. No private
battle W/L or user opponent list is input. All result utilities are synthetic.
"""
from __future__ import annotations

import json
from pathlib import Path

from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.experiments import experiment_request, parse_team, modeled_member
from countercurrent.validation import evaluate_frozen

def b(species, fast, first, second):
    return {"species_id": species, "fast_move": fast, "charged_moves": [first, second]}

P={
 "M": b("melmetal","THUNDER_SHOCK","DOUBLE_IRON_BASH","DYNAMIC_PUNCH"),
 "Mrock":b("melmetal","THUNDER_SHOCK","DOUBLE_IRON_BASH","ROCK_SLIDE"),
 "C": b("clodsire","POISON_STING","EARTHQUAKE","STONE_EDGE"),
 "T": b("talonflame","INCINERATE","FLAME_CHARGE","FLY"),
 "Az":b("azumarill","BUBBLE","ICE_BEAM","PLAY_ROUGH"),
 "Cr":b("cradily","BULLET_SEED","GRASS_KNOT","ROCK_TOMB"),
 "Cor":b("corviknight","SAND_ATTACK","AIR_CUTTER","PAYBACK"),
 "Tk":b("tinkaton","FAIRY_WIND","BULLDOZE","GIGATON_HAMMER"),
 "Ch":b("charjabug","VOLT_SWITCH","X_SCISSOR","DISCHARGE"),
 "G":b("gastrodon","MUD_SLAP","BODY_SLAM","EARTH_POWER"),
 "Gl":b("gligar","FURY_CUTTER","DIG","NIGHT_SLASH"),
 "Ma":b("magcargo","INCINERATE","OVERHEAT","ROCK_TOMB"),
 "Q":b("quagsire","MUD_SHOT","AQUA_TAIL","STONE_EDGE"),
 "Go":b("golisopod","SHADOW_CLAW","LIQUIDATION","X_SCISSOR"),
 "J":b("jellicent","HEX","SURF","SHADOW_BALL"),
 "Dr":b("dragonair","DRAGON_BREATH","AQUA_TAIL","BODY_SLAM"),
 "A":b("altaria","DRAGON_BREATH","SKY_ATTACK","FLAMETHROWER"),
 "He":b("electrode_hisuian","THUNDER_SHOCK","ENERGY_BALL","WILD_CHARGE"),
 "D":b("dunsparce","ROLLOUT","DRILL_RUN","ROCK_SLIDE"),
 "Sk":b("skeledirge","INCINERATE","TORCH_SONG","SHADOW_BALL"),
 "Sw":b("swampert","MUD_SHOT","HYDRO_CANNON","EARTHQUAKE"),
 "F":b("feraligatr","SHADOW_CLAW","HYDRO_CANNON","CRUNCH"),
 "La":b("lapras","PSYWAVE","SURF","ICE_BEAM"),
 "B":b("mandibuzz","SNARL","FOUL_PLAY","AERIAL_ACE"),
 "Ca":b("carbink","ROCK_THROW","MOONBLAST","ROCK_SLIDE"),
 "N":b("ninetales","EMBER","WEATHER_BALL_FIRE","ENERGY_BALL"),
 "Nsh":b("ninetales_shadow","EMBER","WEATHER_BALL_FIRE","ENERGY_BALL"),
 "Th":b("thievul","SUCKER_PUNCH","NIGHT_SLASH","ICY_WIND"),
 "Ri":b("rillaboom","SCRATCH","DRUM_BEATING","EARTH_POWER"),
 "Fe":b("fearow","PECK","DRILL_RUN","DRILL_PECK"),
 "Um":b("umbreon","SNARL","FOUL_PLAY","LAST_RESORT"),
 "Gc":b("corsola_galarian","ASTONISH","NIGHT_SHADE","POWER_GEM"),
 "Bl":b("blastoise","ROLLOUT","HYDRO_CANNON","SKULL_BASH"),
 "De":b("deoxys_defense","LOW_KICK","PSYCHO_BOOST","THUNDERBOLT"),
 "Fl":b("florges","FAIRY_WIND","CHILLING_WATER","MOONBLAST"),
 "Ra":b("raichu","VOLT_SWITCH","VOLT_TACKLE","TRAILBLAZE"),
}

def team(names): return [P[n] for n in names.split()]
# Candidate species below were checked against the historical owner form-only
# roster; dunsparce/carbink are allowed only as hypothetical opponents.
# No claim the owner's species have these moves, CP or IVs equipped.
CANDIDATES=[
 "T Az C",       # Prior favored lineup; reference comparator
 "Ma Gl Mrock",  # Prior runner-up, stress-tested
 "C J M",
 "Cr Ch M",
 "M Cr A",
 "Tk G T",
 "Cor C Cr",
 "G Cr Mrock",
 "Az Cr M",
 "T Cr Mrock",
 "M C Cr",
 "Cor Az G",
 "Ch C T",
 "F Tk B",
 "Cr Tk Gl",
 "J Ch A",
 "C F Cor",
 "M Cr Go",
 "He Az Cor",
 "Cor G Tk",
 "M Az Cr",
 "C Cr F",
]
# Complete species orders published from submitted *opponents* in the
# September 9-16 same-format PokeSHIORI reporting week. Exact moves
# below were NOT observed: they are source-legal modeling choices.
HISTORICAL_PUBLIC=[
 "Th J Tk","Ri Ca Fe","Um Gc Cor","Ri Bl Ca","De Ca D",
]
# These current-week scenarios were NOT observed as exact teams. They
# stress common species and core motifs from the Oct 7-14 reported
# Japanese 3,268-battle multi-league snapshot, PokéMapi current GL Mega
# usage/moves page and third-party GO Battle Log trends.
CURRENT_HYPOTHETICAL=[
 "M A Ch","N Cor Tk","C Q Ch","M Ca J","A T Tk","Ch G M","F C D",
]
# Different, held-back plausible hypothetical combinations; their exact
# teams and moves are *not claimed* to have been recorded by humans.
HOLDOUT=[
 "Cor J M","N Ch Ca","Tk Q A","M T Az","Fl He C",
 "Ca D F","Ra Nsh G","Az Cor Sk","Go Q Ch",
]
PUBLIC_SOURCES={
 "reported_week": "2026-10-07..2026-10-14",
 "season28_multi_league_battles":3268,
 "great_mega_fraction":0.798,
 "source_week_summary":"https://www.poke-shiori.com/usage-ranking/environment",
 "source_species_and_moves":"https://pokemongo-get.com/pvpranking/",
 "source_historical_complete_teams":"https://wanpa189.net/article/gbl-report/gbl-weekly-20260909/",
 "other_crosscheck_not_mixed_in":"https://gobattlelog.com/",
 "note":"Only historical five trios are publicly described as complete. Current trios and ALL chosen exact moves are hypothesis, not crowd-observed. Count 3268 spans 3 leagues and is not used as 3268 simulated battles.",
}

def scenarios(names, prefix, *, older=False):
    return [{"id":f"{prefix}-{i+1}", "basis":"hypothesis",
             "weight":1 if older else 2, "team":team(t)}
            for i,t in enumerate(names)]

def short(r):
    return {
      "team": [(p["species_id"],p["fast_move"],p["charged_moves"]) for p in r["team"]],
      "team_id":r["team_id"],"policy":r["best_tested_policy"],
      "utility":r["battery_utility_bounds"],
      "worst_opponent_policy_lower":r["robust_tested_policy_lower_bound"],
      "resolved":r["resolved_cells"],"total":r["total_cells"],
      "unresolved":r["unresolved_reasons"],
      "scenarios":r["scenario_bounds"],
    }

def main():
    catalog=Catalog.pinned()
    for text in set(CANDIDATES+HISTORICAL_PUBLIC+CURRENT_HYPOTHETICAL+HOLDOUT):
        for member in parse_team(catalog,team(text)):
            modeled_member(catalog,member,load_reference_cpm())
    output=Path("research_output")
    output.mkdir(exist_ok=True)
    prior=team(CANDIDATES[0])
    request={"mode":"review","format_id":"great-mega","team":prior,
      "alternatives":[team(x) for x in CANDIDATES[1:]],
      "max_candidates":len(CANDIDATES),
      "scenarios":scenarios(HISTORICAL_PUBLIC,"public-sept-2026",older=True)+
                  scenarios(CURRENT_HYPOTHETICAL,"public-current-frequency-stress"),
      "own_policies":["protect_cheap","revealed_matchup_protect"],
      "opponent_policies":["protect_cheap","revealed_matchup_preserve"],
      "seeds":[19],"max_turns":750,"max_battles":10000}
    print("PUBLIC_META_SOURCES "+json.dumps(PUBLIC_SOURCES),flush=True)
    print("DISCOVERY_STARTED candidates="+str(len(CANDIDATES))+
          " scenarios="+str(len(request["scenarios"])),flush=True)
    discovery=experiment_request(catalog,request)
    print("DISCOVERY_COMPLETE "+json.dumps({
      "cells":discovery["battery_cells"],
      "results":len(discovery["results"]),
      "leaders":[short(r) for r in discovery["results"][:10]],
    }),flush=True)
    (output/"public_meta_discovery.json").write_text(json.dumps({
      "sources":PUBLIC_SOURCES,"request":request,
      "results":[short(r) for r in discovery["results"]],
      "eligible_for_strategic_ranking":False},indent=2)+"\n")
    # Freeze discovery policy, select 8 discovery finalists plus original
    # and robust prior Magcargo line, regardless of their discovery ranks.
    keep=set(r["team_id"] for r in discovery["results"][:8])
    for name in (CANDIDATES[0],CANDIDATES[1]):
        id_of=next(r["team_id"] for r in discovery["results"] if
            [p["species_id"] for p in r["team"]]==[p["species_id"] for p in team(name)])
        keep.add(id_of)
    selected=[r for r in discovery["results"] if r["team_id"] in keep]
    slim={**discovery,"results":selected}
    frozen_req={
      "format_id":"great-mega",
      "scenarios":scenarios(HOLDOUT,"separate-adversarial"),
      "opponent_policies":["pivot_first","revealed_matchup_protect"],
      "seeds":[37,59],"max_turns":750,"max_battles":10000}
    print("HOLDOUT_STARTED finalists="+str(len(selected))+
          " scenarios="+str(len(HOLDOUT)),flush=True)
    held=evaluate_frozen(catalog,slim,frozen_req)
    holdrows=[]
    for original,result in zip(selected,held["results_in_frozen_discovery_order_not_test_ranked"]):
        holdrows.append({"team":short(original),"holdout_utility":result["battery_utility_bounds"],
                         "holdout_worst_opponent_policy_lower":result["robust_tested_policy_lower_bound"],
                         "resolved":result["resolved_cells"],"total":result["total_cells"],
                         "scenarios":result["scenario_bounds"],
                         "unresolved":result["unresolved_reasons"]})
    print("HOLDOUT_COMPLETE "+json.dumps({
      "finalists":len(holdrows),
      "cells":sum(r["total"] for r in holdrows),
      "ranking_by_discovery":[{"team":[x[0] for x in r["team"]["team"]],
              "discovery_utility":r["team"]["utility"],
              "holdout_utility":r["holdout_utility"],
              "holdout_worst_opponent_policy_lower":r["holdout_worst_opponent_policy_lower"],
              "resolved":r["resolved"],"total":r["total"]}
              for r in holdrows]}),flush=True)
    (output/"public_meta_frozen_holdout.json").write_text(json.dumps({
      "source":PUBLIC_SOURCES,"discovery_request":request,
      "holdout_request":frozen_req,"results":holdrows,
      "eligible_for_strategic_ranking":False},indent=2)+"\n")

if __name__=="__main__": main()

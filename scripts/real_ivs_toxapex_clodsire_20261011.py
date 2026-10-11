"""Exact owner-IV team comparison, October 11 Great League Mega Edition.

Owner's actual outcomes do not enter this comparison. Opponents, equipped
moves and their reference IVs are stress *hypotheses* inspired by contemporary
usage, not logged complete-team observations. 2026 meta references:
https://pokemongo.gamewith.jp/article/show/581184
https://www.poke-shiori.com/usage-ranking/environment
No special-state/Mega opponent is simulated in the ordinary adapter.
"""
from __future__ import annotations

import json
from pathlib import Path

from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.experiments import experiment_request, modeled_member, parse_team, parse_build
from research_engine.battle_state_core import ordinary_damage, Move

def b(s,f,c1,c2,iv=None):
    x={"species_id":s,"fast_move":f,"charged_moves":[c1,c2]}
    if iv is not None: x["ivs"]=list(iv)
    return x

P={
"M":b("melmetal","THUNDER_SHOCK","DOUBLE_IRON_BASH","DYNAMIC_PUNCH"),
"Sa":b("sableye","SHADOW_CLAW","FOUL_PLAY","POWER_GEM"),
"A":b("altaria","DRAGON_BREATH","SKY_ATTACK","FLAMETHROWER"),
"Ju":b("jumpluff","FAIRY_WIND","ACROBATICS","ENERGY_BALL"),
"Tk":b("tinkaton","FAIRY_WIND","BULLDOZE","GIGATON_HAMMER"),
"G":b("gastrodon","MUD_SLAP","BODY_SLAM","EARTH_POWER"),
"C":b("clodsire","POISON_STING","EARTHQUAKE","STONE_EDGE"),
"T":b("talonflame","INCINERATE","FLAME_CHARGE","FLY"),
"F":b("feraligatr","SHADOW_CLAW","HYDRO_CANNON","CRUNCH"),
"B":b("mandibuzz","SNARL","AERIAL_ACE","FOUL_PLAY"),
"Em":b("empoleon","STEEL_WING","HYDRO_CANNON","DRILL_PECK"),
"Az":b("azumarill","BUBBLE","ICE_BEAM","PLAY_ROUGH"),
"Q":b("quagsire","MUD_SHOT","AQUA_TAIL","STONE_EDGE"),
"Co":b("corviknight","SAND_ATTACK","SKY_ATTACK","PAYBACK"),
"D":b("dunsparce","ROLLOUT","DRILL_RUN","ROCK_SLIDE"),
"Cr":b("cradily","BULLET_SEED","GRASS_KNOT","ROCK_SLIDE"),
"J":b("jellicent","HEX","SURF","SHADOW_BALL"),
"Ra":b("raikou","THUNDER_SHOCK","WILD_CHARGE","AURA_SPHERE"),
"Sk":b("skeledirge","INCINERATE","DISARMING_VOICE","SHADOW_BALL"),
"W":b("whimsicott","FAIRY_WIND","GRASS_KNOT","MOONBLAST"),
"Nsh":b("ninetales_shadow","FIRE_SPIN","WEATHER_BALL_FIRE","SCORCHING_SANDS"),
"Esh":b("empoleon_shadow","STEEL_WING","HYDRO_CANNON","DRILL_PECK"),
"Gf":b("stunfisk_galarian","MUD_SHOT","ROCK_SLIDE","EARTHQUAKE"),
"S":b("sandaconda","MUD_SHOT","EARTH_POWER","WRAP"),
"Ch":b("charjabug","VOLT_SWITCH","DISCHARGE","X_SCISSOR"),
"Ma":b("magcargo","INCINERATE","OVERHEAT","ROCK_TOMB"),
"Mag":b("magnezone","VOLT_SWITCH","WILD_CHARGE","MIRROR_SHOT"),
"Ty":b("typhlosion","INCINERATE","BLAST_BURN","THUNDER_PUNCH"),
"Sw":b("swampert","MUD_SHOT","HYDRO_CANNON","EARTHQUAKE"),
"Ri":b("rillaboom","SCRATCH","DRUM_BEATING","EARTH_POWER"),
"Ca":b("carbink","ROCK_THROW","MOONBLAST","ROCK_SLIDE"),
"Gl":b("gligar","FURY_CUTTER","DIG","NIGHT_SLASH"),
}
SCENARIOS=[
("current-melmetal-sableye-altaria","M Sa A"),
("fairy-grass-ground","Ju Tk G"),
("double-poison","C T F"),
("steel-water-fairy","B Em Az"),
("mudboy-steel-rock","Q Co D"),
("grass-ghost-electric","Cr J Ra"),
("fire-poison-fairy","Sk C W"),
("shadow-fire-shadow-steel-ground","Nsh Esh Gf"),
("ground-water-grass","S F Ju"),
("corviknight-clodsire-azu","Co C Az"),
("feraligatr-gastrodon-charjabug","F G Ch"),
("water-grass-steel","J Cr M"),
("steel-fire-water","M T Az"),
("magnezone-azu-gastrodon","Mag Az G"),
("fire-charjabug-mudboy","Ty Ch Q"),
("fairy-double-ground","W G Q"),
("double-water-rock","Az Sw Ca"),
("double-fairy","W Tk Ca"),
("fire-rock-ground","Ma G Cr"),
("electric-bug-steel","Ch Mag Co"),
]
THREATS={
"corviknight":"SAND_ATTACK", "clodsire":"POISON_STING",
"melmetal":"THUNDER_SHOCK","cradily":"BULLET_SEED",
"charjabug":"VOLT_SWITCH","feraligatr":"SHADOW_CLAW",
"golisopod":"SHADOW_CLAW","tinkaton":"FAIRY_WIND",
"jellicent":"HEX","dunsparce":"ROLLOUT",
"altaria":"DRAGON_BREATH","talonflame":"INCINERATE",
"gastrodon":"MUD_SLAP","quagsire":"MUD_SHOT",
"magnezone":"VOLT_SWITCH","swampert":"MUD_SHOT",
"azumarill":"BUBBLE","serperior":"VINE_WHIP",
"mightyena":"SUCKER_PUNCH","ninetales_shadow":"EMBER",
"skeledirge":"INCINERATE","lapras":"PSYWAVE",
"carbink":"ROCK_THROW","deoxys_defense":"COUNTER",
"florges":"FAIRY_WIND",
}
TAL=(4,6,14)
CLODS=[(0,15,10),(3,13,14),(4,6,13)]
TOXES=[(3,9,3),(1,9,14)]

def team_for(tox,clod):
    return [
        b("talonflame","INCINERATE","FLAME_CHARGE","FLY",TAL),
        b("toxapex","POISON_JAB","BRINE","GUNK_SHOT",tox),
        b("clodsire","POISON_STING","EARTHQUAKE","STONE_EDGE",clod),
    ]

def statrow(mem):
    c=mem.combatant
    return {"iv":None, "attack":c.attack,"defense":c.defense,"hp":c.hp,
            "stat_product":c.attack*c.defense*c.hp}

def main():
    catalog=Catalog.pinned()
    cpms=load_reference_cpm()
    output=Path("research_output")
    output.mkdir(exist_ok=True)
    stats={}
    candidates=[]
    for tox in TOXES:
        for clod in CLODS:
            team=team_for(tox,clod)
            for mem in parse_team(catalog,team):
                modeled_member(catalog,mem,cpms)
            candidates.append(team)
            stats[f"tox{tox}-clod{clod}"]={
                "team":team,
                "members":[{**statrow(modeled_member(catalog,mem,cpms)),
                    "iv":list(mem.ivs)} for mem in parse_team(catalog,team)]
            }
    print("IV_ACTUAL_STATS "+json.dumps(stats),flush=True)
    # Direct attack and defense breakpoint audit, exact single-hit unbuffed
    # damage versus the source's published reference IV for each threat.
    audit=[]
    base_tox=[modeled_member(catalog,parse_build(catalog,team_for(t,CLODS[0])[1]),cpms)
              for t in TOXES]
    base_clod=[modeled_member(catalog,parse_build(catalog,team_for(TOXES[0],c)[2]),cpms)
               for c in CLODS]
    tox_moves=["POISON_JAB","BRINE","GUNK_SHOT"]
    for sid,move_id in THREATS.items():
        p=catalog.species[sid]
        ref=p["defaultIVs"]["cp1500"]
        candidate=b(sid,move_id,p["chargedMoves"][0],
                    p["chargedMoves"][1] if len(p["chargedMoves"])>1 else p["chargedMoves"][0],
                    tuple(ref[1:]))
        if candidate["charged_moves"][0] == candidate["charged_moves"][1]:
            candidate["charged_moves"]=candidate["charged_moves"][:1]
        enemy=modeled_member(catalog,parse_build(catalog,candidate),cpms)
        incoming=enemy.fast
        other={
           "species":sid,"opponent_fast":move_id,
           "opponent_reference_iv":ref[1:],
           "opponent_reference_stats":statrow(enemy),
           "incoming_fast_tox": [ordinary_damage(enemy.combatant, own.combatant, incoming)
                                 for own in base_tox],
           "tox_damage":{m:[ordinary_damage(own.combatant,enemy.combatant,
                                           Move.from_gm(catalog.moves[m]))
                            for own in base_tox] for m in tox_moves},
           "incoming_fast_clod":[ordinary_damage(enemy.combatant,own.combatant,incoming)
                                 for own in base_clod],
           "clod_sting":[ordinary_damage(own.combatant,enemy.combatant,
                                         Move.from_gm(catalog.moves["POISON_STING"]))
                         for own in base_clod]
        }
        audit.append(other)
    (output/"exact_iv_breakpoints.json").write_text(json.dumps({
        "order":{"toxapex":TOXES,"clodsire":CLODS},
        "reference":"Countercurrent pinned source reference IVs; no enemy buffs; no shields; no energy or charge timers",
        "stats":stats, "threats":audit},indent=2)+"\n")
    print("IV_BREAKPOINTS "+json.dumps([
        {k:v for k,v in r.items() if k in ("species","incoming_fast_tox","incoming_fast_clod","tox_damage","clod_sting")}
        for r in audit if len(set(r["incoming_fast_tox"]))>1 or
        len(set(r["tox_damage"]["POISON_JAB"]))>1 or
        len(set(r["incoming_fast_clod"]))>1]),flush=True)
    scenarios=[{"id":id,"basis":"adversarial","team":[P[name] for name in ids.split()]}
               for id,ids in SCENARIOS]
    req={
        "mode":"review","format_id":"great-mega",
        "team":candidates[0],"alternatives":candidates[1:],
        "max_candidates":6,"scenarios":scenarios,
        "own_policies":["revealed_matchup_protect"],
        "opponent_policies":["protect_cheap","pivot_first","post_charge_pivot","revealed_matchup_preserve"],
        "seeds":[17,41],"max_turns":750,"max_battles":10000}
    print("IV_TEAM_BATTERY_START "+json.dumps({"variants":6,"scenarios":len(scenarios)}),flush=True)
    report=experiment_request(catalog,req)
    results=[]
    for row in report["results"]:
        t=row["team"][1]["ivs"]
        c=row["team"][2]["ivs"]
        rec={"toxapex_ivs":t,"clodsire_ivs":c,"utility":row["battery_utility_bounds"],
             "worst_opponent_policy_lower":row["robust_tested_policy_lower_bound"],
             "resolved":row["resolved_cells"],"total":row["total_cells"],
             "unresolved":row["unresolved_reasons"],"scenarios":row["scenario_bounds"]}
        results.append(rec)
        print("IV_TEAM_RESULT "+json.dumps(rec),flush=True)
    (output/"exact_iv_team_comparison.json").write_text(json.dumps({
        "request":req,"results":results,"cells":report["battery_cells"],
        "meta_assumptions":"All 20 complete opposing teams and their movesets are hypotheses, not extracted from crowd battle logs.",
        "observed_opponent_results_used":False,"live_mechanics_or_form_legality_verified":False,
        "eligible_for_strategic_ranking":False},indent=2)+"\n")
    print("IV_TEAM_BATTERY_END "+json.dumps({"cells":report["battery_cells"],"candidate_count":len(results),
                                               "resolved":sum(x["resolved"] for x in results)}),flush=True)

if __name__=="__main__":main()

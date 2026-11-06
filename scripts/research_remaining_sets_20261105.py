"""Nov 5 quick team comparison: public team hypotheses, no private battle uploads.

Diagnostic only. The simulator is not an accurate human shield or real-time
switch-clock model; top synthetic scores are NOT predicted GBL win rates.
"""
from __future__ import annotations
from collections import defaultdict
from countercurrent.catalog import Catalog
from countercurrent.experiments import experiment_request

def b(species, fast, a, z):
    return {"species_id":species,"fast_move":fast,"charged_moves":[a,z]}

B = {
 "thievul":b("thievul","SUCKER_PUNCH","NIGHT_SLASH","ICY_WIND"),
 "nido":b("nidoqueen","MUD_SLAP","POISON_FANG","EARTH_POWER"),
 "forre":b("forretress","VOLT_SWITCH","SAND_TOMB","ROCK_TOMB"),
 "tink":b("tinkaton","FAIRY_WIND","GIGATON_HAMMER","BULLDOZE"),
 "mimi":b("mimikyu","SHADOW_CLAW","SHADOW_SNEAK","PLAY_ROUGH"),
 "cramo":b("cramorant","PECK","SURF","FLY"),
 "melmetal":b("melmetal","THUNDER_SHOCK","DOUBLE_IRON_BASH","DYNAMIC_PUNCH"),
 "marowak":b("marowak","MUD_SLAP","BONE_CLUB","ROCK_SLIDE"),
 "azu":b("azumarill","BUBBLE","ICE_BEAM","PLAY_ROUGH"),
 "talon":b("talonflame","INCINERATE","FLY","BRAVE_BIRD"),
 "clod":b("clodsire","POISON_STING","EARTHQUAKE","STONE_EDGE"),
 "toxapex":b("toxapex","BITE","BRINE","SLUDGE_WAVE"),
 "stun":b("stunfisk","THUNDER_SHOCK","MUD_BOMB","DISCHARGE"),
 "corvi":b("corviknight","SAND_ATTACK","AIR_CUTTER","IRON_HEAD"),
 "s_nine":b("ninetales_shadow","EMBER","WEATHER_BALL_FIRE","ENERGY_BALL"),
 "ninetales":b("ninetales","EMBER","WEATHER_BALL_FIRE","ENERGY_BALL"),
 "florges":b("florges","FAIRY_WIND","CHILLING_WATER","MOONBLAST"),
 "morpeko":b("morpeko_full_belly","THUNDER_SHOCK","AURA_WHEEL_ELECTRIC","PSYCHIC_FANGS"),
 "quag_mud":b("quagsire","MUD_SHOT","MUD_BOMB","STONE_EDGE"),
 "quag_aqua":b("quagsire","MUD_SHOT","AQUA_TAIL","STONE_EDGE"),
 "duns":b("dunsparce","ROLLOUT","DRILL_RUN","ROCK_SLIDE"),
 "seismi":b("seismitoad","MUD_SHOT","ICY_WIND","EARTH_POWER"),
 "gast":b("gastrodon","MUD_SLAP","BODY_SLAM","EARTH_POWER"),
 "feraligatr":b("feraligatr","SHADOW_CLAW","HYDRO_CANNON","ICE_BEAM"),
 "corsola":b("corsola_galarian","ASTONISH","NIGHT_SHADE","POWER_GEM"),
 "charja":b("charjabug","VOLT_SWITCH","X_SCISSOR","DISCHARGE"),
 "mega_sableye":b("sableye_mega","SHADOW_CLAW","FOUL_PLAY","DRAIN_PUNCH"),
 "rilla":b("rillaboom","SCRATCH","DRUM_BEATING","EARTH_POWER"),
 "umbreon":b("umbreon","SNARL","DARK_PULSE","LAST_RESORT"),
 "vigoroth":b("vigoroth","SCRATCH","BODY_SLAM","BULLDOZE"),
 "raichu":b("raichu","VOLT_SWITCH","WILD_CHARGE","BRICK_BREAK"),
 "hydra":b("hydreigon","DRAGON_BREATH","BRUTAL_SWING","FLY"),
 "altaria":b("altaria","DRAGON_BREATH","MOONBLAST","FLAMETHROWER"),
 "diggersby":b("diggersby","MUD_SHOT","FIRE_PUNCH","SCORCHING_SANDS"),
 "snorlax":b("snorlax","PSYWAVE","BODY_SLAM","EARTHQUAKE"),
 "electrode":b("electrode_hisuian","THUNDER_SHOCK","WILD_CHARGE","ENERGY_BALL"),
 "swamp":b("swampert","MUD_SHOT","HYDRO_CANNON","EARTHQUAKE"),
 "crad":b("cradily","ACID","ROCK_TOMB","GRASS_KNOT"),
 "magcargo":b("magcargo","EMBER","ROCK_TOMB","OVERHEAT"),
 "fearow":b("fearow","PECK","DRILL_PECK","DRILL_RUN"),
 "mantine":b("mantine","WING_ATTACK","TWISTER","WATER_PULSE"),
 "wiggly":b("wigglytuff","CHARM","ICY_WIND","SWIFT"),
 "primarina":b("primarina","WATERFALL","SPARKLING_ARIA","MOONBLAST"),
 "houndoom":b("houndoom_shadow","INCINERATE","FOUL_PLAY","TRAILBLAZE"),
 "turto":b("turtonator","INCINERATE","BRUTAL_SWING","DRAGON_CLAW"),
}
public_structures = [
 ("p_melmetal_altaria_mimikyu",["melmetal","altaria","mimi"]),
 ("p_cramo_mimikyu_melmetal",["cramo","mimi","melmetal"]),
 ("p_cramo_tink_corvi",["cramo","tink","corvi"]),
 ("p_altaria_melmetal_nine",["altaria","melmetal","ninetales"]),
 ("p_charja_diggersby_snorlax",["charja","diggersby","snorlax"]),
 ("p_florges_charja_marowak",["florges","charja","marowak"]),
 ("p_florges_electrode_nine",["florges","electrode","ninetales"]),
 ("p_thievul_jellicent_tink",["thievul","corsola","tink"]),
 ("p_hydra_corvi_tink",["hydra","corvi","tink"]),
 ("p_rillaboom_cramo_stun",["rilla","cramo","stun"]),
 ("p_marowak_clod_duns",["marowak","clod","duns"]),
 ("p_quag_mimikyu_tink",["quag_aqua","mimi","tink"]),
 ("p_clod_cramo_tink",["clod","cramo","tink"]),
 ("p_morpeko_mimikyu_cramo",["morpeko","mimi","cramo"]),
 ("p_crad_swamp_talon",["crad","swamp","talon"]),
 ("p_corvi_mimikyu_azu",["corvi","mimi","azu"]),
 ("p_forre_florges_gast",["forre","florges","gast"]),
 ("p_melmetal_mimikyu_megasableye",["melmetal","mimi","mega_sableye"]),
 ("p_shadow_nine_snorlax_azu",["s_nine","snorlax","azu"]),
 ("p_umbreon_corsola_corvi",["umbreon","corsola","corvi"]),
 # Explicit adversarial composition hypotheses, not public battle observations.
 ("hyp_fairy_water_steel",["florges","azu","melmetal"]),
 ("hyp_electric_flying_ground",["raichu","corvi","gast"]),
 ("hyp_fire_dark_ghost",["houndoom","umbreon","corsola"]),
 ("hyp_steel_ground_fairy",["melmetal","quag_aqua","wiggly"]),
 ("hyp_fast_water_flyer",["morpeko","primarina","mantine"]),
]
candidate_comps = [
 ["nido","thievul","cramo"],["thievul","nido","cramo"],["thievul","cramo","nido"],
 ["nido","cramo","thievul"],["thievul","forre","nido"],["nido","thievul","forre"],
 ["thievul","nido","forre"],["nido","tink","mimi"],["mimi","nido","tink"],
 ["tink","nido","mimi"],["nido","tink","thievul"],["thievul","nido","tink"],
 ["nido","tink","cramo"],["tink","nido","cramo"],["thievul","tink","cramo"],
 ["thievul","cramo","tink"],["thievul","forre","tink"],["tink","thievul","forre"],
 ["thievul","melmetal","cramo"],["thievul","cramo","melmetal"],["thievul","melmetal","nido"],
 ["nido","thievul","melmetal"],["thievul","corvi","nido"],["nido","thievul","corvi"],
 ["thievul","corvi","cramo"],["thievul","charja","nido"],["thievul","stun","cramo"],
 ["stun","thievul","corvi"],["thievul","florges","marowak"],["thievul","florges","nido"],
 ["thievul","azu","nido"],["thievul","azu","forre"],["thievul","azu","corvi"],
 ["nido","azu","talon"],["talon","azu","clod"],["talon","toxapex","clod"],
 ["nido","toxapex","corvi"],["thievul","toxapex","marowak"],["thievul","toxapex","corvi"],
 ["thievul","ninetales","tink"],["ninetales","thievul","cramo"],["ninetales","thievul","azu"],
 ["ninetales","melmetal","cramo"],["s_nine","thievul","cramo"],["s_nine","thievul","melmetal"],
 ["s_nine","nido","cramo"],["s_nine","morpeko","clod"],["morpeko","corvi","marowak"],
 ["morpeko","nido","corvi"],["morpeko","tink","cramo"],["morpeko","nido","cramo"],
 ["morpeko","thievul","tink"],["morpeko","thievul","marowak"],["morpeko","thievul","forre"],
 ["morpeko","marowak","tink"],["marowak","thievul","cramo"],["marowak","tink","cramo"],
 ["marowak","thievul","corvi"],["thievul","seismi","corvi"],["seismi","thievul","tink"],
 ["thievul","gast","cramo"],["nido","seismi","thievul"],["nido","clod","cramo"],
 ["thievul","mega_sableye","cramo"],["thievul","mega_sableye","forre"],
 ["mega_sableye","nido","cramo"],["mimi","duns","quag_mud"],["turto","cramo","tink"],
 ["mimi","duns","quag_aqua"],["nido","thievul","fearow"],["thievul","mantine","nido"],
 ["nido","thievul","mantine"],["thievul","rilla","corvi"],["thievul","electrode","marowak"],
]
cat=Catalog.pinned()
def admissible(keys):
    for key in keys:
        b=B[key]
        s=cat.species.get(b["species_id"])
        if not s or b["fast_move"] not in s.get("fastMoves",()) or any(
                m not in s.get("chargedMoves",()) for m in b["charged_moves"]):
            return False
    return True
bad={k for k in B if not admissible([k])}
print("INVALID_SOURCE_BUILDS",sorted(bad),flush=True)
viable=[(i,comp) for i,comp in enumerate(candidate_comps) if admissible(comp)]
structures=[(name,comps) for name,comps in public_structures if admissible(comps)]
print("VALID_CANDIDATES",len(viable),"VALID_SCENARIOS",len(structures),flush=True)
def team(keys):return [B[k] for k in keys]
scenarios=[{"id":name,"basis":"hypothesis","weight":1,"team":team(keys)} for name,keys in structures]
baseline=next((team(keys) for _,keys in viable if keys==["nido","tink","mimi"]),team(viable[0][1]))
alternatives=[team(keys) for _,keys in viable if team(keys)!=baseline]
req={
 "mode":"review","format_id":"Mega Great November 2026 public-composition stress test",
 "ruleset_id":"mega_great_1500_v1","cp_cap":1500,"eligibility_mode":"source_released",
 "team":baseline,"alternatives":alternatives,"max_candidates":200,
 "own_policies":["revealed_matchup_protect","bank_for_coverage_protect"],
 "opponent_policies":["revealed_matchup_protect","preserve_expensive"],
 "scenarios":scenarios,"seeds":[0],"max_turns":900,"max_battles":100000}
result=experiment_request(cat,req)
rows=result["results"]
by_id={row["team_id"]:row for row in rows}
print("BATTERY_CELLS",result["battery_cells"],"TEAMS",len(rows),flush=True)
for ix,row in enumerate(rows[:50],1):
    labels=[m["species_id"] for m in row["team"]]
    print("RANK",ix,"TEAM","/".join(labels),"SCORE",round(row["battery_utility_bounds"][0],4),
          "ROBUST",round(row["robust_tested_policy_lower_bound"],4),
          "POL",row["best_tested_policy"],"RESOLVED",row["resolved_cells"],"/",row["total_cells"],flush=True)
print("BASELINE",[(m["species_id"],m["fast_move"],m["charged_moves"]) for m in baseline])
# Shape of per-scenario success: compare key practical finalists without assuming shield knowledge.
for row in rows:
    labels="/".join(m["species_id"] for m in row["team"])
    if labels in {
       "nidoqueen/thievul/cramorant","thievul/nidoqueen/cramorant",
       "thievul/forretress/nidoqueen","nidoqueen/thievul/forretress",
       "nidoqueen/tinkaton/mimikyu","thievul/tinkaton/cramorant",
       "morpeko_full_belly/corviknight/marowak","ninetales_shadow/thievul/cramorant",
       "thievul/melmetal/cramorant","marowak/thievul/cramorant"}:
        vals=row["scenario_bounds"]
        print("DETAIL",labels,"worst scenarios",sorted(
            ((k,round(v[0],3)) for k,v in vals.items()),key=lambda x:x[1])[:10],flush=True)

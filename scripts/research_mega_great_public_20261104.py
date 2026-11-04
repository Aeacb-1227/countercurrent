"""Reproducible *public-composition* full-3v3 exploratory Countercurrent comparison.

Only published PokeSHIORI/BattleFlow team structures enter this file.
Moves/IVs, opponent style, and order not established by the provider are
explicit hypotheses, not logged player decisions. No private user logs are
committed. Do not interpret model utility as a calibrated GBL win rate.
"""
import json
from countercurrent.catalog import Catalog
from countercurrent.experiments import experiment_request

def k(s, fast, c1, c2):
    return {"species_id":s, "fast_move":fast, "charged_moves":[c1,c2]}
C={
"crad_acid":k("cradily","ACID","ROCK_TOMB","GRASS_KNOT"),
"crad_seed":k("cradily","BULLET_SEED","ROCK_SLIDE","GRASS_KNOT"),
"crad_edge":k("cradily","BULLET_SEED","STONE_EDGE","GRASS_KNOT"),
"corvi":k("corviknight","SAND_ATTACK","AIR_CUTTER","IRON_HEAD"),
"quag":k("quagsire","MUD_SHOT","AQUA_TAIL","STONE_EDGE"),
"duns":k("dunsparce","ASTONISH","DRILL_RUN","ROCK_SLIDE"),
"thievul":k("thievul","SUCKER_PUNCH","NIGHT_SLASH","ICY_WIND"),
"thievul_play":k("thievul","SUCKER_PUNCH","NIGHT_SLASH","PLAY_ROUGH"),
"ninetales_shadow":k("ninetales_shadow","EMBER","WEATHER_BALL_FIRE","SCORCHING_SANDS"),
"tink":k("tinkaton","FAIRY_WIND","GIGATON_HAMMER","BULLDOZE"),
"mimikyu":k("mimikyu","SHADOW_CLAW","SHADOW_SNEAK","PLAY_ROUGH"),
"melmetal":k("melmetal","THUNDER_SHOCK","DOUBLE_IRON_BASH","DYNAMIC_PUNCH"),
"jellicent":k("jellicent","HEX","SURF","SHADOW_BALL"),
"turto":k("turtonator","INCINERATE","BRUTAL_SWING","DRAGON_CLAW"),
"cramo":k("cramorant","PECK","SURF","FLY"),
"charja":k("charjabug","VOLT_SWITCH","X_SCISSOR","DISCHARGE"),
"diggers":k("diggersby","MUD_SHOT","FIRE_PUNCH","SCORCHING_SANDS"),
"snorlax":k("snorlax","PSYWAVE","BODY_SLAM","EARTHQUAKE"),
"florges":k("florges","FAIRY_WIND","CHILLING_WATER","MOONBLAST"),
"marowak":k("marowak","MUD_SLAP","BONE_CLUB","ROCK_SLIDE"),
"altaria":k("altaria","DRAGON_BREATH","MOONBLAST","FLAMETHROWER"),
"ninetales":k("ninetales","EMBER","WEATHER_BALL_FIRE","ENERGY_BALL"),
"hydra":k("hydreigon","DRAGON_BREATH","BRUTAL_SWING","FLY"),
"swampert":k("swampert","MUD_SHOT","HYDRO_CANNON","EARTHQUAKE"),
"talon":k("talonflame","INCINERATE","FLY","BRAVE_BIRD"),
"pachi":k("pachirisu","VOLT_SWITCH","THUNDERBOLT","THUNDER_PUNCH"),
"stunfisk":k("stunfisk","THUNDER_SHOCK","MUD_BOMB","DISCHARGE"),
"azumarill":k("azumarill","BUBBLE","ICE_BEAM","PLAY_ROUGH"),
"clodsire":k("clodsire","POISON_STING","EARTHQUAKE","STONE_EDGE"),
"electrode_h":k("electrode_hisuian","THUNDER_SHOCK","WILD_CHARGE","ENERGY_BALL"),
"rillaboom":k("rillaboom","SCRATCH","DRUM_BEATING","EARTH_POWER"),
"morpeko":k("morpeko_full_belly","THUNDER_SHOCK","AURA_WHEEL_ELECTRIC","PSYCHIC_FANGS"),
}
def team(*args):return [C[x] for x in args]
candidates=[
 ("control_yesterday",team("turto","cramo","tink")),
 ("crad_acid_corvi_quag",team("crad_acid","corvi","quag")),
 ("crad_seed_corvi_quag",team("crad_seed","corvi","quag")),
 ("crad_edge_corvi_quag",team("crad_edge","corvi","quag")),
 ("crad_seed_corvi_duns",team("crad_seed","corvi","duns")),
 ("crad_acid_corvi_duns",team("crad_acid","corvi","duns")),
 ("crad_seed_corvi_thievul",team("crad_seed","corvi","thievul")),
 ("crad_seed_quag_mimikyu",team("crad_seed","quag","mimikyu")),
 ("crad_seed_mimikyu_quag",team("crad_seed","mimikyu","quag")),
 ("crad_seed_mimikyu_duns",team("crad_seed","mimikyu","duns")),
 ("crad_seed_thievul_quag",team("crad_seed","thievul","quag")),
 ("crad_seed_thievul_azumarill",team("crad_seed","thievul","azumarill")),
 ("crad_seed_corvi_ninetales_shadow",team("crad_seed","corvi","ninetales_shadow")),
 ("crad_seed_corvi_thievul_playrough",team("crad_seed","corvi","thievul_play")),
 ("quag_thievul_corvi",team("quag","thievul","corvi")),
 ("duns_quag_thievul",team("duns","quag","thievul")),
 ("crad_seed_corvi_mimikyu",team("crad_seed","corvi","mimikyu")),
 ("crad_seed_melmetal_mimikyu",team("crad_seed","melmetal","mimikyu")),
 ("crad_seed_thievul_melmetal",team("crad_seed","thievul","melmetal")),
 ("crad_seed_thievul_tink",team("crad_seed","thievul","tink")),
 ("crad_seed_duns_melmetal",team("crad_seed","duns","melmetal")),
 ("thievul_jellicent_tink",team("thievul","jellicent","tink")),
 ("crad_seed_quag_corvi",team("crad_seed","quag","corvi")),
 ("corvi_thievul_crad",team("corvi","thievul","crad_seed")),
 ("corvi_quag_crad",team("corvi","quag","crad_seed")),
 ("pachi_cramo_tink",team("pachi","cramo","tink")),
 ("corvi_duns_crad",team("corvi","duns","crad_seed")),
]
# These team *structures* are from dated, logged public opponent-party tables,
# including current season aggregates and prior October 6-13 sample.
# Exact equipped moves and IVs are explicit unverified hypotheses.
structures=[
 ("ps_charjabug_diggersby_snorlax",("charja","diggers","snorlax")),
 ("ps_florges_charjabug_marowak",("florges","charja","marowak")),
 ("ps_florges_charjabug_diggersby",("florges","charja","diggers")),
 ("ps_thievul_jellicent_tinkaton",("thievul","jellicent","tink")),
 ("ps_altaria_melmetal_ninetales",("altaria","melmetal","ninetales")),
 ("ps_hydreigon_corviknight_tinkaton",("hydra","corvi","tink")),
 ("ps_melmetal_altaria_mimikyu",("melmetal","altaria","mimikyu")),
 ("ps_altaria_corviknight_melmetal",("altaria","corvi","melmetal")),
 ("ps_melmetal_mimikyu_tinkaton",("melmetal","mimikyu","tink")),
 ("ps_rillaboom_cramorant_stunfisk",("rillaboom","cramo","stunfisk")),
 ("ps_cradily_swampert_talonflame",("crad_seed","swampert","talon")),
 ("ps_melmetal_cramorant_mimikyu",("melmetal","cramo","mimikyu")),
 ("ps_mimikyu_morpeko_cramorant",("mimikyu","morpeko","cramo")),
 ("ps_corviknight_mimikyu_azumarill",("corvi","mimikyu","azumarill")),
 ("ps_quagsire_mimikyu_tinkaton",("quag","mimikyu","tink")),
 ("ps_clodsire_cramorant_tinkaton",("clodsire","cramo","tink")),
]
scenarios=[{"id":name,"basis":"hypothesis","weight":1,"team":team(*roles)} for name,roles in structures]
request={
"mode":"review","format_id":"Mega Great 2026 historical public team composition sensitivity",
"ruleset_id":"mega_great_1500_v1","cp_cap":1500,"eligibility_mode":"source_released",
"team":candidates[0][1],"alternatives":[x[1] for x in candidates[1:]],
"own_policies":["revealed_matchup_protect","survival_protect","catch_guard_protect"],
"opponent_policies":["revealed_matchup_protect","preserve_expensive"],
"scenarios":scenarios,"seeds":[0],"search_seed":1104,
"max_battles":10000,"max_candidates":len(candidates),"max_turns":800,
}
print("PUBLIC_EVIDENCE_COMPARE_BEGIN",flush=True)
print("candidates",len(candidates),"historical_structures",len(scenarios),"own_policies",len(request["own_policies"]),flush=True)
catalog=Catalog.pinned()
out=experiment_request(catalog,request)
print("status",out.get("status"),"ranked",out.get("eligible_for_strategic_ranking"),"results",len(out.get("results",[])),flush=True)
def key_builds(members):
    return tuple((m["species_id"],m["fast_move"],tuple(sorted(m["charged_moves"])))
                 for m in members)
reverse={key_builds(members):label for label,members in candidates}
for row in out.get("results",[]):
    t=row.get("team",[])
    label=reverse.get(key_builds(t),"unknown")
    score=row.get("battery_utility_bounds",[])
    print("TEAM",label,",".join(x["species_id"] for x in t),"utility_bounds",score,
          "policy",row.get("best_tested_policy"),"robust",row.get("robust_tested_policy_lower_bound"),
          "resolved",row.get("resolved_cells"),"unresolved",row.get("unresolved_reasons"),
          "worst_cases",sorted(row.get("scenario_bounds",{}).items(),key=lambda x:x[1][0])[:4],flush=True)
print("PUBLIC_EVIDENCE_COMPARE_END",flush=True)

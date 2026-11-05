"""Reproducible *public-composition* full-3v3 exploratory Countercurrent comparison.

November 5 finalist follow-up: candidate builds from 172-team broad pass, with
multiple own/opponent policies and two CMP branches. This is still stylized
mechanical testing, not a fitted shield-prediction or a GBL win-rate model.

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

# Broad source-declared variations: gear and bait/debuff counterfactuals; no personal logs.
C.update({
  "crad_tomb": k("cradily","ACID","ROCK_TOMB","GRASS_KNOT"),
  "crad_seed_tomb": k("cradily","BULLET_SEED","ROCK_TOMB","GRASS_KNOT"),
  "crad_infest_tomb": k("cradily","INFESTATION","ROCK_TOMB","GRASS_KNOT"),
  "crad_slide": k("cradily","ACID","ROCK_SLIDE","GRASS_KNOT"),
  "corvi_sky": k("corviknight","SAND_ATTACK","SKY_ATTACK","IRON_HEAD"),
  "corvi_pay": k("corviknight","SAND_ATTACK","SKY_ATTACK","PAYBACK"),
  "quag_acid": k("quagsire","MUD_SHOT","AQUA_TAIL","ACID_SPRAY"),
  "quag_sludge": k("quagsire","MUD_SHOT","AQUA_TAIL","SLUDGE_BOMB"),
  "quag_s": k("quagsire_shadow","MUD_SHOT","AQUA_TAIL","STONE_EDGE"),
  "duns_roll": k("dunsparce","ROLLOUT","DRILL_RUN","ROCK_SLIDE"),
  "melmetal_rock": k("melmetal","THUNDER_SHOCK","DOUBLE_IRON_BASH","ROCK_SLIDE"),
  "melmetal_super": k("melmetal","THUNDER_SHOCK","DOUBLE_IRON_BASH","SUPER_POWER"),
  "mimi_thunder": k("mimikyu","SHADOW_CLAW","SHADOW_SNEAK","THUNDER"),
  "tink_play": k("tinkaton","FAIRY_WIND","GIGATON_HAMMER","PLAY_ROUGH"),
  "ferr_thunder": k("ferrothorn","BULLET_SEED","POWER_WHIP","THUNDER"),
  "ferr_steel": k("ferrothorn","BULLET_SEED","POWER_WHIP","FLASH_CANNON"),
  "forre_tomb": k("forretress","VOLT_SWITCH","ROCK_TOMB","SAND_TOMB"),
  "forre_heavy": k("forretress","VOLT_SWITCH","HEAVY_SLAM","ROCK_TOMB"),
  "gast": k("gastrodon","MUD_SLAP","BODY_SLAM","EARTH_POWER"),
  "seismi": k("seismitoad","MUD_SHOT","ICY_WIND","EARTH_POWER"),
  "seismi_sludge": k("seismitoad","MUD_SHOT","SLUDGE_BOMB","EARTH_POWER"),
  "whis": k("whiscash","MUD_SHOT","SCALD","BLIZZARD"),
  "whis_mud": k("whiscash","MUD_SHOT","SCALD","MUD_BOMB"),
  "miltank": k("miltank","ROLLOUT","BODY_SLAM","ICE_BEAM"),
  "miltank_ground": k("miltank","ROLLOUT","BODY_SLAM","HIGH_HORSEPOWER"),
  "ludicolo": k("ludicolo","BUBBLE","SCALD","ENERGY_BALL"),
  "ludicolo_ice": k("ludicolo","BUBBLE","WEATHER_BALL_WATER","ICE_BEAM"),
  "toxapex": k("toxapex","POISON_JAB","BRINE","SLUDGE_WAVE"),
  "fearow": k("fearow","PECK","DRILL_PECK","DRILL_RUN"),
  "gliscor": k("gliscor","SAND_ATTACK","NIGHT_SLASH","EARTHQUAKE"),
  "gliscor_sand": k("gliscor","SAND_ATTACK","NIGHT_SLASH","SAND_TOMB"),
  "annih": k("annihilape","COUNTER","RAGE_FIST","CLOSE_COMBAT"),
  "annih_ice": k("annihilape","COUNTER","RAGE_FIST","ICE_PUNCH"),
  "crust": k("crustle","FURY_CUTTER","ROCK_BLAST","X_SCISSOR"),
  "lapras": k("lapras","PSYWAVE","SPARKLING_ARIA","ICE_BEAM"),
  "mantine": k("mantine","WING_ATTACK","TWISTER","WATER_PULSE"),
  "qwil_h": k("qwilfish_hisuian","POISON_STING","AQUA_TAIL","SHADOW_BALL"),
  "qwil_h_ice": k("qwilfish_hisuian","POISON_STING","AQUA_TAIL","ICE_BEAM"),
  "overqwil": k("overqwil","POISON_STING","AQUA_TAIL","SHADOW_BALL"),
  "g_weez": k("weezing_galarian","FAIRY_WIND","BRUTAL_SWING","OVERHEAT"),
  "bellibolt": k("bellibolt","THUNDER_SHOCK","PARABOLIC_CHARGE","ZAP_CANNON"),
  "carbink": k("carbink","ROCK_THROW","ROCK_SLIDE","MOONBLAST"),
  "corsola": k("corsola_galarian","ASTONISH","NIGHT_SHADE","POWER_GEM"),
  "sableye_mega": k("sableye_mega","SHADOW_CLAW","FOUL_PLAY","DAZZLING_GLEAM"),
  "sableye_mega_dr": k("sableye_mega","SHADOW_CLAW","FOUL_PLAY","DRAIN_PUNCH"),
  "sableye": k("sableye","SHADOW_CLAW","FOUL_PLAY","DRAIN_PUNCH"),
  "stunfisk_mud": k("stunfisk","MUD_SHOT","MUD_BOMB","DISCHARGE"),
  "electrode_swift": k("electrode_hisuian","THUNDER_SHOCK","SWIFT","ENERGY_BALL"),
  "charja_bite": k("charjabug","BUG_BITE","X_SCISSOR","DISCHARGE"),
  "charja_spark": k("charjabug","SPARK","X_SCISSOR","DISCHARGE"),
  "tort": k("torterra","MUD_SLAP","STONE_EDGE","FRENZY_PLANT"),
  "ches": k("chesnaught","VINE_WHIP","FRENZY_PLANT","THUNDER_PUNCH"),
  "rillaboom_fp": k("rillaboom","SCRATCH","FRENZY_PLANT","EARTH_POWER"),
  "serp": k("serperior","VINE_WHIP","FRENZY_PLANT","LEAF_TORNADO"),
  "golis": k("golisopod","SHADOW_CLAW","LIQUIDATION","X_SCISSOR"),
  "walrein": k("walrein","POWDER_SNOW","ICICLE_SPEAR","EARTHQUAKE"),
  "tropius": k("tropius","AIR_SLASH","LEAF_BLADE","BRUTAL_SWING"),
  "lycanroc": k("lycanroc_midnight","COUNTER","PSYCHIC_FANGS","STONE_EDGE"),
  "hippowdon": k("hippowdon","SAND_ATTACK","BODY_SLAM","SCORCHING_SANDS"),
  "machamp": k("machamp","KARATE_CHOP","CROSS_CHOP","ROCK_SLIDE"),
  "primarina": k("primarina","WATERFALL","SPARKLING_ARIA","MOONBLAST"),
  "deoxys": k("deoxys_defense","COUNTER","ROCK_SLIDE","THUNDERBOLT"),
  "umbreon": k("umbreon","SNARL","FOUL_PLAY","PSYCHIC"),
  "lickilicky": k("lickilicky","ROLLOUT","BODY_SLAM","SHADOW_BALL"),
  "blastoise": k("blastoise","ROLLOUT","HYDRO_CANNON","ICE_BEAM"),
  "feraligatr": k("feraligatr","SHADOW_CLAW","HYDRO_CANNON","ICE_BEAM"),
  "ninetales_energy": k("ninetales_shadow","EMBER","WEATHER_BALL_FIRE","ENERGY_BALL"),
  "ninetales_scorch": k("ninetales_shadow","EMBER","WEATHER_BALL_FIRE","SCORCHING_SANDS"),
  "hydra_s": k("hydreigon_shadow","DRAGON_BREATH","BRUTAL_SWING","FLY"),
  "altaria_moon": k("altaria","DRAGON_BREATH","MOONBLAST","FLAMETHROWER"),
  "azumarill_hydro": k("azumarill","BUBBLE","HYDRO_PUMP","PLAY_ROUGH"),
  "mimi": k("mimikyu","SHADOW_CLAW","SHADOW_SNEAK","PLAY_ROUGH"),
  "jelli_ice": k("jellicent","HEX","SURF","ICE_BEAM"),
  "jelli_shadow": k("jellicent","HEX","SURF","SHADOW_BALL"),
  "malamar_mega": k("malamar_mega","PSYWAVE","FOUL_PLAY","SUPER_POWER"),
})

fresh_compositions = [["crad_tomb","corvi","quag"],["crad_tomb","corvi","thievul"],["crad_tomb","corvi","duns"],["crad_tomb","corvi","mimikyu"],["crad_tomb","melmetal","mimikyu"],["crad_tomb","quag","thievul"],["crad_seed_tomb","corvi","quag"],["crad_seed_tomb","corvi","thievul"],["crad_slide","corvi","quag"],["crad_infest_tomb","corvi","quag"],["crad_tomb","corvi_sky","quag"],["crad_tomb","corvi_pay","quag"],["crad_tomb","charja_bite","corvi"],["crad_tomb","melmetal","florges"],["crad_tomb","melmetal","duns"],["crad_tomb","jelli_shadow","corvi"],["crad_tomb","seismi","corvi"],["crad_tomb","forre_tomb","quag"],["crad_tomb","forre_heavy","mimikyu"],["duns","quag","thievul"],["duns_roll","quag","thievul"],["duns","quag","corvi"],["duns","quag","ferr_thunder"],["duns","melmetal","quag"],["duns","melmetal","gast"],["duns","miltank_ground","quag"],["duns","annih_ice","quag"],["quag","thievul","corvi"],["quag","melmetal","thievul"],["quag","melmetal","mimikyu"],["quag","melmetal","charja"],["quag","melmetal","ninetales_energy"],["quag","corvi","mimikyu"],["quag","corvi","florges"],["quag","ferr_thunder","corvi"],["quag","jelli_shadow","melmetal"],["quag","forre_tomb","mimikyu"],["quag_s","corvi","thievul"],["quag_acid","corvi","florges"],["quag_sludge","corvi","thievul"],["gast","corvi","mimikyu"],["gast","melmetal","thievul"],["gast","corvi","florges"],["gast","ninetales_energy","mimikyu"],["gast","ferr_steel","corvi"],["whis","corvi","melmetal"],["whis","thievul","melmetal"],["whis","forre_heavy","mimikyu"],["whis_mud","corvi","florges"],["seismi","corvi","mimikyu"],["seismi","melmetal","charja"],["seismi_sludge","ninetales_energy","corvi"],["stunfisk","corvi","thievul"],["stunfisk","miltank","corvi"],["stunfisk","charja_bite","mimikyu"],["stunfisk_mud","ninetales_energy","mimikyu"],["stunfisk","sableye_mega","corvi"],["ferr_thunder","quag","mimikyu"],["ferr_thunder","marowak","thievul"],["ferr_thunder","jelli_shadow","corvi"],["ferr_thunder","ninetales_energy","duns"],["ferr_steel","quag","thievul"],["ferr_steel","sableye_mega","marowak"],["forre_tomb","jelli_shadow","florges"],["forre_tomb","quag","thievul"],["forre_tomb","gast","mimikyu"],["forre_heavy","quag","mimi"],["forre_heavy","charja_spark","florges"],["ludicolo","corvi","thievul"],["ludicolo_ice","melmetal","thievul"],["ludicolo_ice","marowak","corvi"],["miltank","quag","corvi"],["miltank","charja_spark","marowak"],["miltank_ground","melmetal","cramo"],["toxapex","melmetal","quag"],["toxapex","corvi","gast"],["fearow","melmetal","quag"],["fearow","ferr_steel","jellicent"],["fearow","stunfisk_mud","tink"],["gliscor","corvi","jelli_shadow"],["gliscor","melmetal","mimikyu"],["gliscor_sand","ferr_thunder","mimikyu"],["annih","quag","melmetal"],["annih_ice","corvi","jelli_shadow"],["annih_ice","ferr_thunder","ninetales_scorch"],["crust","gast","florges"],["crust","quag","mimikyu"],["lapras","marowak","melmetal"],["lapras","ferr_thunder","thievul"],["mantine","melmetal","quag"],["mantine","forre_tomb","thievul"],["qwil_h","corvi","quag"],["qwil_h","melmetal","gast"],["qwil_h_ice","ferr_thunder","duns"],["overqwil","corvi","quag"],["g_weez","melmetal","gast"],["g_weez","quag","corvi"],["bellibolt","quag","mimikyu"],["bellibolt","gast","corvi"],["carbink","quag","melmetal"],["carbink","gast","thievul"],["corsola","melmetal","quag"],["corsola","corvi","florges"],["sableye_mega","corvi","quag"],["sableye_mega","melmetal","quag"],["sableye_mega","florges","gast"],["sableye_mega_dr","melmetal","corvi"],["malamar_mega","ferr_thunder","corvi"],["malamar_mega","quag","ninetales_scorch"],["electrode_h","quag","corvi"],["electrode_h","gast","mimikyu"],["electrode_swift","quag","melmetal"],["charja_bite","quag","corvi"],["charja_spark","gast","mimikyu"],["charja","melmetal","quag"],["tort","melmetal","cramo"],["tort","jelli_shadow","corvi"],["ches","melmetal","thievul"],["ches","jelli_shadow","corvi"],["rillaboom_fp","corvi","marowak"],["serp","melmetal","quag"],["golis","melmetal","gast"],["golis","corvi","ninetales_scorch"],["walrein","melmetal","quag"],["tropius","quag","melmetal"],["lycanroc","jelli_shadow","corvi"],["hippowdon","mimikyu","corvi"],["machamp","corvi","jelli_shadow"],["primarina","melmetal","quag"],["deoxys","quag","melmetal"],["umbreon","corvi","gast"],["lickilicky","quag","melmetal"],["blastoise","melmetal","thievul"],["feraligatr","corvi","thievul"],["altaria_moon","melmetal","quag"],["ninetales_scorch","melmetal","jelli_shadow"],["hydra_s","melmetal","quag"],["azumarill_hydro","melmetal","thievul"],["mimi","melmetal","quag"],["mimi","ferr_thunder","corvi"],["jelli_ice","melmetal","marowak"],["corvi","duns","gast"],["corvi","melmetal","quag"],["corvi","charja","quag"],["corvi","ninetales_energy","mimikyu"]]
for ix, comp in enumerate(fresh_compositions):
    candidates.append(("wide_%03d_%s" % (ix, "_".join(comp)), team(*comp)))


# Pinned-source legal coverage variant: Quagsire has non-elite Ground spam.
C["quag_mud"] = k("quagsire","MUD_SHOT","MUD_BOMB","STONE_EDGE")

# Follow-up: test all exact forms of promising core, key alternatives, and
# representative atypical debuff/reputation builds under multiple policies.
# Do not present returned utility as ladder performance or a calibrated shield prior.

deep_compositions = [["hydra_s","melmetal","quag"],["hydra_s","melmetal","quag_s"],["mimi","melmetal","quag"],["melmetal","quag","mimi"],["quag","melmetal","mimi"],["mimi","melmetal","quag_acid"],["mimi","melmetal","quag_mud"],["mimi","melmetal","quag_sludge"],["mimi","melmetal_rock","quag"],["mimi","melmetal_super","quag"],["mimi_thunder","melmetal","quag"],["corsola","melmetal","quag"],["duns","melmetal","quag"],["duns_roll","melmetal","quag"],["whis","thievul","melmetal"],["whis","corvi","melmetal"],["whis","melmetal","mimi"],["quag","forre_tomb","mimi"],["quag","forre_heavy","mimi"],["quag","corvi","mimi"],["gast","corvi","mimi"],["gast","melmetal","mimi"],["forre_tomb","gast","mimi"],["crad_tomb","melmetal","mimi"],["crad_slide","melmetal","mimi"],["crad_seed_tomb","melmetal","mimi"],["crad_seed","melmetal","mimi"],["crad_tomb","corvi","quag"],["crad_seed","corvi","quag"],["crad_tomb","corvi","thievul"],["crad_seed","corvi","thievul"],["ferr_thunder","quag","mimi"],["ferr_steel","quag","mimi"],["bellibolt","quag","mimi"],["stunfisk","corvi","thievul"],["sableye_mega","melmetal","quag"],["malamar_mega","quag","ninetales_scorch"],["electrode_h","melmetal","quag"],["marowak","melmetal","mimi"],["charja","melmetal","quag"],["toxapex","melmetal","quag"],["tink","melmetal","quag"]]
candidates = [("control_yesterday", team("turto","cramo","tink"))]
candidates.extend(("final_%02d_%s" % (i, "_".join(comp)), team(*comp))
                  for i, comp in enumerate(deep_compositions))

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

structures.extend([
 ("ps_melmetal_altaria_megasableye",("melmetal","altaria","sableye_mega")),
 ("ps_florges_electrode_ninetales",("florges","electrode_h","ninetales")),
 ("ps_rillaboom_carbink_fearow",("rillaboom","carbink","fearow")),
 ("ps_marowak_clodsire_dunsparce",("marowak","clodsire","duns")),
 ("ps_annihilape_carbink_dunsparce",("annih","carbink","duns")),
 ("ps_umbreon_corsola_corviknight",("umbreon","corsola","corvi")),
 ("ps_melmetal_mimikyu_megasableye",("melmetal","mimikyu","sableye_mega")),
 ("hyp_charjabug_diggersby_gastrodon",("charja","diggers","gast")),
 ("ps_forretress_florges_gastrodon",("forre_tomb","florges","gast")),
 ("ps_corviknight_mimikyu_hydreigon",("corvi","mimikyu","hydra_s")),
 ("hyp_quagsire_melmetal_cramorant",("quag","melmetal","cramo")),
 ("hyp_rillaboom_cramorant_stunfisk_alt",("rillaboom","cramo","stunfisk")),
])

scenarios=[{"id":name,"basis":"hypothesis","weight":1,"team":team(*roles)} for name,roles in structures]
request={
"mode":"review","format_id":"Mega Great 2026 historical public team composition sensitivity",
"ruleset_id":"mega_great_1500_v1","cp_cap":1500,"eligibility_mode":"source_released",
"team":candidates[0][1],"alternatives":[x[1] for x in candidates[1:]],
"own_policies":["revealed_matchup_protect","bank_for_coverage_protect"],
"opponent_policies":["revealed_matchup_protect","preserve_expensive","disguise_first_protect"],
"scenarios":scenarios,"seeds":[0],"search_seed":1104,
"max_battles":100000,"max_candidates":len(candidates),"max_turns":800,
}
print("PUBLIC_EVIDENCE_COMPARE_BEGIN",flush=True)
print("candidate_source_wide_compositions",len(candidates),"historical_structures",len(scenarios),"own_policies",len(request["own_policies"]),flush=True)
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

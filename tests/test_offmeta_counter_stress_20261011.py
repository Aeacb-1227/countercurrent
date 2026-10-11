"""Post-selection ADVERSARIAL sensitivity test for Oct 11 off-meta finalists.

These are specially constructed anti-Dark/Dragon, Fairy and general meta
teams, NOT random/empirical current GBL usage. This is *not* a new untouched
holdout because the test was built after seeing earlier results.
No owner wins, roster, or other personal results appear anywhere here.
"""
import json
import unittest

from countercurrent.catalog import Catalog
from countercurrent.experiments import experiment_request, source_pool
from scripts.high_end_discovery_20261010 import select_loadouts, b, team_key

def bld(species,fast,c1,c2):
    return b(species,fast,c1,c2)

T=bld("talonflame","INCINERATE","FLAME_CHARGE","FLY")
Az=bld("azumarill","BUBBLE","ICE_BEAM","PLAY_ROUGH")
C=bld("clodsire","POISON_STING","EARTHQUAKE","STONE_EDGE")
Gu=bld("guzzlord","DRAGON_TAIL","BRUTAL_SWING","DRAGON_CLAW")
Se=bld("serperior","VINE_WHIP","FRENZY_PLANT","GRASS_KNOT")
Ki=bld("kingdra","DRAGON_BREATH","HYDRO_PUMP","OUTRAGE")
Ju=bld("jumpluff","INFESTATION","ACROBATICS","SOLAR_BEAM")
Sa=bld("samurott","WATERFALL","HYDRO_CANNON","MEGAHORN")
Ma=bld("magcargo","INCINERATE","OVERHEAT","ROCK_TOMB")
Gl=bld("gligar","FURY_CUTTER","DIG","NIGHT_SLASH")
M=bld("melmetal","THUNDER_SHOCK","DOUBLE_IRON_BASH","ROCK_SLIDE")
To=bld("toxapex","POISON_JAB","BRINE","GUNK_SHOT")
F=bld("feraligatr","SHADOW_CLAW","CRUNCH","HYDRO_CANNON")
Co=bld("corviknight","SAND_ATTACK","PAYBACK","SKY_ATTACK")

FINALS=[
  ("unseen_guzzlord",[Gu,Az,C]),
  ("baseline",[T,Az,C]),
  ("unseen_serperior",[T,Se,C]),
  ("unseen_jumpluff",[T,Ju,C]),
  ("unseen_kingdra",[T,Ki,C]),
  ("unseen_samurott",[Sa,Az,C]),
  ("prior_control",[Ma,Gl,M]),
  ("unseen_toxapex",[T,To,C]),
  ("previous_other",[F,Co,C]),
]

COUNTERS=[
    ("whimsicott","azumarill","melmetal"),
    ("wigglytuff","quagsire","tinkaton"),
    ("togekiss","gligar","clodsire"),
    ("clefable","gastrodon","ferrothorn"),
    ("carbink","mandibuzz","quagsire"),
    ("azumarill","jellicent","charjabug"),
    ("malamar","wigglytuff","toxapex"),
    ("whimsicott","skeledirge","melmetal"),
    ("tinkaton","azumarill","cradily"),
    ("clefable","charjabug","feraligatr"),
    ("dunsparce","azumarill","feraligatr"),
    ("talonflame","serperior","whimsicott"),
    ("feraligatr","corviknight","clodsire"),
    ("jellicent","mandibuzz","tinkaton"),
    ("swampert_shadow","golisopod","clodsire"),
    ("quagsire","azumarill","mandibuzz"),
    ("golisopod","feraligatr","whimsicott"),
    ("skeledirge","quagsire","wigglytuff"),
    ("clodsire","toxapex","malamar"),
    ("dewgong","walrein","gligar"),
    ("empoleon","togekiss","ferrothorn"),
    ("whimsicott","carbink","azumarill"),
    ("wigglytuff","malamar","jumpluff"),
    ("tinkaton","melmetal","whimsicott"),
]

class PostSelectionStress(unittest.TestCase):
    def test_new_counterteam_sensitivity(self):
        catalog=Catalog.pinned()
        groups,_=source_pool(catalog)
        pool=select_loadouts(catalog,groups)
        best={}
        for options in pool.values():
            for opt in options:
                best.setdefault(opt["species_id"],opt)
        cases=[]
        excluded=[]
        for i,trio in enumerate(COUNTERS):
            missing=[x for x in trio if x not in best]
            if missing:
                excluded.append({"case":i,"unavailable":missing})
                continue
            cases.append({"id":"anti_counter_"+str(i),"basis":"adversarial",
                          "team":[best[x] for x in trio]})
        print("COUNTER_STRESS_COVERAGE",json.dumps({
            "candidate_teams":len(FINALS),
            "counterteam_scenarios":len(cases),
            "excluded":excluded,
            "opponent_move_sets_hypothetical":True,
            "adaptive_post_selection_not_independent_holdout":True,
        }),flush=True)
        self.assertGreaterEqual(len(cases),18)
        report=experiment_request(catalog,{
            "mode":"review","format_id":"great-mega",
            "team":FINALS[0][1],
            "alternatives":[x[1] for x in FINALS[1:]],
            "max_candidates":len(FINALS),
            "scenarios":cases,
            "own_policies":["protect_cheap","bank_then_throw"],
            "opponent_policies":["protect_cheap","pivot_first",
                                 "post_charge_pivot","revealed_matchup_protect"],
            "seeds":[49,59],"max_turns":750,"max_battles":20000,
        })
        for row in report["results"]:
            label=next((name for name,team in FINALS
                        if team_key(team)==team_key(row["team"])),"unmapped")
            print("COUNTER_STRESS_RESULT",json.dumps({
                "label":label,"team":row["team"],"utility":row["battery_utility_bounds"],
                "worst_opponent_policy_lower":row["robust_tested_policy_lower_bound"],
                "own_policy":row["best_tested_policy"],
                "resolved":row["resolved_cells"],"total":row["total_cells"],
                "unresolved":row["unresolved_reasons"],
            },sort_keys=True),flush=True)
        self.assertEqual(len(report["results"]),len(FINALS))
        self.assertFalse(report["eligible_for_strategic_ranking"])

if __name__=="__main__":
    unittest.main()

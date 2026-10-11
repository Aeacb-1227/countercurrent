"""October 11, 2026 meta-shaped follow-up using COMPLETE observed opposing triples.

ONLY opposing three-species observations; no owner roster, match outcomes, Elo,
or user outcomes. Actual opposing moves were not observed, so all loadouts
below are hypothetical efficiency-selected source move combinations.
The second and third observed slots are reveal order, not verified intent.
This is a sensitivity test and is not calibrated ladder evaluation.
"""
import json
import unittest

from countercurrent.catalog import Catalog
from countercurrent.experiments import experiment_request, source_pool
from scripts.high_end_discovery_20261010 import select_loadouts, b, team_key

# Normalized from 23 complete opponent-only recorded Great Mega triples.
# Source IDs below are hypotheses; unknown/unmodelable forms are excluded as
# COMPLETE triples, never filled in with a substitute Pokemon.
OBSERVED = [
  ("dunsparce","golisopod","charjabug"),
  ("ninetales_shadow","swampert_shadow","feraligatr_shadow"),
  ("talonflame","castform","cradily_shadow"),
  ("magcargo","abomasnow","clodsire"),
  ("melmetal","mimikyu","araquanid"),
  ("wigglytuff","jellicent","venusaur"),
  ("skeledirge","raichu","cradily"),
  ("lapras","cherrim_overcast","morpeko_full_belly"),
  ("talonflame_shadow","charjabug_shadow","quagsire_shadow"),
  ("magnezone_shadow","azumarill","quagsire"),
  ("kommo_o","cradily","seismitoad"),
  ("turtonator","dragonair","fearow"),
  ("mightyena","thievul","togekiss"),
  ("pidgeot","gastrodon","lickilicky"),
  ("hypno","skeledirge","umbreon"),
  ("quagsire","melmetal","altaria"),
  ("ninetales_alolan_shadow","dunsparce","annihilape"),
  ("greninja","gourgeist","clodsire"),
  ("lickilicky","electrode_hisuian","corsola_galarian"),
  ("ninetales","mimikyu","altaria"),
  ("morpeko_full_belly","jellicent","hypno"),
  ("clodsire","pidgeot","carbink"),
  ("cramorant","marowak","ninetales"),
]

T=b("talonflame","INCINERATE","FLAME_CHARGE","FLY")
Az=b("azumarill","BUBBLE","ICE_BEAM","PLAY_ROUGH")
C=b("clodsire","POISON_STING","EARTHQUAKE","STONE_EDGE")
Ma=b("magcargo","INCINERATE","OVERHEAT","ROCK_TOMB")
Gl=b("gligar","FURY_CUTTER","DIG","NIGHT_SLASH")
M=b("melmetal","THUNDER_SHOCK","DOUBLE_IRON_BASH","ROCK_SLIDE")

class ObservationShapedBattery(unittest.TestCase):
    def test_offmeta_survives_observed_complete_teams_and_move_edits(self):
        catalog=Catalog.pinned()
        groups,_=source_pool(catalog)
        pool=select_loadouts(catalog,groups)
        best={}
        for options in pool.values():
            for opt in options:
                best.setdefault(opt["species_id"],opt)
        cases=[]
        excluded=[]
        for i,triple in enumerate(OBSERVED):
            missing=[s for s in triple if s not in best]
            if missing:
                excluded.append({"index":i,"unresolved_or_unsupported":missing})
            else:
                team=[best[s] for s in triple]
                # Include both legal backline orders: reveal order is not
                # necessarily safe-switch/closer preference.
                for swapped in (False,True):
                    ordered=team if not swapped else [team[0],team[2],team[1]]
                    cases.append({"id":"observed_species_hyp_moves_"+str(i)+"_"+str(int(swapped)),
                                  "basis":"adversarial","team":ordered})
        print("OBSERVED_META_COVERAGE",json.dumps({
            "complete_observed_triples":len(OBSERVED),
            "modelable_triples":len(cases)//2,
            "modeled_cases_with_swapped_backlines":len(cases),
            "excluded_entire_triples":excluded,
            "opponent_moves": "source efficiency hypotheses, NOT observed",
        }),flush=True)
        self.assertGreaterEqual(len(cases),20)
        teams=[[T,Az,C],[Ma,Gl,M]]
        descriptions=["baseline","previous_control"]
        def put(team,label):
            if all(team_key(team)!=team_key(t) for t in teams):
                teams.append(team); descriptions.append(label)
        for species in ("serperior","serperior_shadow","samurott","toxapex",
                        "guzzlord","kingdra","starmie","ferrothorn","jumpluff",
                        "malamar","drapion","dewgong"):
            if species not in best:
                continue
            if species in ("samurott","guzzlord"):
                put([best[species],Az,C],"unseen_lead:"+species)
            else:
                put([T,best[species],C],"unseen_pivot:"+species)
        # Explore real available Serperior second charged attacks, not only
        # the earlier Grass Knot/Frenzy Plant automatically selected pairing.
        for s in ("serperior","serperior_shadow"):
            if s not in catalog.species:
                continue
            entry=catalog.species[s]
            print("SERPERIOR_SOURCE_MOVES",json.dumps({
                "species_id":s,"fast":entry["fastMoves"],"charged":entry["chargedMoves"]}),flush=True)
            if "FRENZY_PLANT" not in entry["chargedMoves"]:
                continue
            for second in entry["chargedMoves"]:
                if second=="FRENZY_PLANT":
                    continue
                for fast in entry["fastMoves"]:
                    put([T,b(s,fast,"FRENZY_PLANT",second),C],
                        "serperior_moveset:"+s+":"+fast+":"+second)
        print("OBSERVED_META_CANDIDATES",len(teams),flush=True)
        request={
            "mode":"review","format_id":"great-mega","team":teams[0],
            "alternatives":teams[1:],"max_candidates":len(teams),
            "scenarios":cases,"own_policies":["protect_cheap"],
            "opponent_policies":["protect_cheap","pivot_first","post_charge_pivot"],
            "seeds":[37],"max_turns":750,"max_battles":20000,
        }
        report=experiment_request(catalog,request)
        for row in report["results"]:
            idx=next((i for i,t in enumerate(teams)
                      if team_key(t)==team_key(row["team"])),None)
            print("OBSERVED_META_RESULT",json.dumps({
                "label":descriptions[idx] if idx is not None else "unmapped",
                "team":row["team"],
                "utility":row["battery_utility_bounds"],
                "worst_opponent_policy_lower":row["robust_tested_policy_lower_bound"],
                "resolved":row["resolved_cells"],
                "total":row["total_cells"],
                "unresolved":row["unresolved_reasons"],
            },sort_keys=True),flush=True)
        self.assertEqual(len(report["results"]),len(teams))
        self.assertFalse(report["eligible_for_strategic_ranking"])

if __name__=="__main__":
    unittest.main()

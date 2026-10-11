"""Compare Poison Toxapex charge options on exact owner specimens.

The 20 opponents are fixed *hypothetical* adversarial teams, NOT community
observations or validated ladder encounter weights. The Toxapex policy
families are heuristics and cannot imply real human charge timing.
"""
from __future__ import annotations
import json
from pathlib import Path
from countercurrent.catalog import Catalog
from countercurrent.experiments import experiment_request
from scripts.real_ivs_toxapex_clodsire_20261011 import SCENARIOS, P, team_for

def lineup(poison):
    t=team_for((3,9,3),(0,15,10))
    t[1]["charged_moves"]=["BRINE",poison]
    return t

def compact(r):
    return {"poison":next(m for m in r["team"][1]["charged_moves"] if m!="BRINE"),
            "team":r["team"],"overall_bounds":r["battery_utility_bounds"],
            "robust_lower":r["robust_tested_policy_lower_bound"],
            "selected_policy":r["best_tested_policy"],
            "own_policy_results":{
                name:{"utility":z["battery_utility_bounds"],
                      "worst_opponent_policy":z["worst_opponent_policy_lower_bound"]}
                for name,z in r["policy_results"].items()},
            "paired_delta_vs_sludge":r.get("paired_delta_bounds_vs_original_same_policy"),
            "scenario_bounds":r["scenario_bounds"],
            "resolved":r["resolved_cells"],"total":r["total_cells"]}

def main():
    catalog=Catalog.pinned()
    base=lineup("SLUDGE_WAVE")
    gunk=lineup("GUNK_SHOT")
    scenarios=[{"id":name,"basis":"adversarial",
                "team":[P[species] for species in opposing.split()]}
                for name,opposing in SCENARIOS]
    req={"mode":"review","format_id":"great-mega","team":base,"alternatives":[gunk],
         "max_candidates":2,"scenarios":scenarios,
         "own_policies":["protect_cheap","revealed_matchup_protect","bank_then_throw"],
         "opponent_policies":["protect_cheap","pivot_first",
                              "post_charge_pivot","revealed_matchup_preserve"],
         "seeds":[17,41],"max_turns":750,"max_battles":5000}
    print("TOX_CHARGE_START "+json.dumps({"cells_planned":2*20*3*4*2*2,
           "owner_tox_ivs":[3,9,3],"owner_clod_ivs":[0,15,10],"owner_talon_ivs":[4,6,14],
           "note":"poison choice when Brine is available is policy driven, not calibrated human tactics"}),flush=True)
    result=experiment_request(catalog,req)
    rows=[compact(r) for r in result["results"]]
    out=Path("research_output");out.mkdir(exist_ok=True)
    (out/"toxapex_sludge_wave_vs_gunk.json").write_text(json.dumps({
        "request":req,"cells":result["battery_cells"],"results":rows,
        "source_class":"declared hypothetical opposing teams; no private results or real population weights",
        "human_execution_calibrated":False,"eligible_for_strategic_ranking":False,
        "limitation":"Moves are often automatically thrown at first available energy; bank_then_throw is a deliberately different, unrealistic timing stress-policy."},indent=2)+"\n")
    for row in rows: print("TOX_CHARGE_RESULT "+json.dumps(row),flush=True)
    print("TOX_CHARGE_END "+json.dumps({"cells":result["battery_cells"]}),flush=True)

if __name__=="__main__":main()

"""Third, explicitly posthoc adversarial sensitivity battery.

Five finalists were selected after inspecting an earlier synthetic holdout.
This additional battery is a stress test, not an independently preregistered
real-game validation or a calibrated expected GBL win rate.
"""
import json
import unittest

from countercurrent.catalog import Catalog
from countercurrent.experiments import experiment_request

def b(species, fast, first, second):
    return {"species_id": species, "fast_move": fast,
            "charged_moves": [first, second]}

T = b("talonflame","INCINERATE","FLAME_CHARGE","FLY")
Az = b("azumarill","BUBBLE","ICE_BEAM","PLAY_ROUGH")
C = b("clodsire","POISON_STING","EARTHQUAKE","STONE_EDGE")
Ma = b("magcargo","INCINERATE","OVERHEAT","ROCK_TOMB")
Gl = b("gligar","FURY_CUTTER","DIG","NIGHT_SLASH")
M = b("melmetal","THUNDER_SHOCK","DOUBLE_IRON_BASH","ROCK_SLIDE")
M2 = b("melmetal","THUNDER_SHOCK","DOUBLE_IRON_BASH","DYNAMIC_PUNCH")
Sa = b("sableye","SHADOW_CLAW","FOUL_PLAY","POWER_GEM")
Em = b("empoleon","METAL_SOUND","FLASH_CANNON","HYDRO_CANNON")
Em2 = b("empoleon","STEEL_WING","HYDRO_CANNON","DRILL_PECK")
Ty = b("typhlosion","EMBER","BLAST_BURN","OVERHEAT")
J = b("jellicent","HEX","SHADOW_BALL","SURF")
F = b("feraligatr","SHADOW_CLAW","CRUNCH","HYDRO_CANNON")
Co = b("corviknight","SAND_ATTACK","PAYBACK","SKY_ATTACK")
Ju = b("jumpluff","FAIRY_WIND","ACROBATICS","ENERGY_BALL")
Tk = b("tinkaton","FAIRY_WIND","BULLDOZE","GIGATON_HAMMER")
G = b("gastrodon","MUD_SLAP","BODY_SLAM","EARTH_POWER")
Q = b("quagsire","MUD_SHOT","AQUA_TAIL","STONE_EDGE")
D = b("dunsparce","ROLLOUT","DRILL_RUN","ROCK_SLIDE")
Cr = b("cradily","BULLET_SEED","ROCK_SLIDE","GRASS_KNOT")
Ra = b("raikou","THUNDER_SHOCK","WILD_CHARGE","AURA_SPHERE")
Sk = b("skeledirge","INCINERATE","DISARMING_VOICE","SHADOW_BALL")
W = b("whimsicott","FAIRY_WIND","GRASS_KNOT","MOONBLAST")
Nsh = b("ninetales_shadow","FIRE_SPIN","WEATHER_BALL_FIRE","SCORCHING_SANDS")
Esh = b("empoleon_shadow","STEEL_WING","HYDRO_CANNON","DRILL_PECK")
Gf = b("stunfisk_galarian","MUD_SHOT","ROCK_SLIDE","EARTHQUAKE")
S = b("sandaconda","MUD_SHOT","EARTH_POWER","WRAP")
B = b("mandibuzz","SNARL","AERIAL_ACE","FOUL_PLAY")


class ThirdAdversarialBattery(unittest.TestCase):
    def test_frozen_protect_policy_on_new_combinations(self):
        baseline = [T, Az, C]
        contenders = [
            [Ma, Gl, M], [Sa, Em, Ty], [C, J, M2], [F, Co, C]
        ]
        adversaries = [
            [Ju,Tk,G], [C,T,F], [B,Em2,Az], [Q,Co,D],
            [Cr,J,Ra], [Sk,C,W], [Nsh,Esh,Gf], [S,F,Ju],
        ]
        request = {
            "mode":"review","format_id":"great-hypothesis",
            "team":baseline,"alternatives":contenders,"max_candidates":5,
            "scenarios":[{"id":"third_posthoc_"+str(i),"basis":"adversarial","team":team}
                         for i,team in enumerate(adversaries)],
            "own_policies":["shield_tree_cheap"],
            "opponent_policies":["shield_tree_pivot","shield_tree_post_charge_pivot","shield_tree_sacrifice"],
            "seeds":[57,83],"max_turns":750,"max_battles":1000,
        }
        result = experiment_request(Catalog.pinned(), request)
        self.assertEqual(result["battery_cells"], 480)
        self.assertEqual(len(result["results"]), 5)
        self.assertFalse(result["eligible_for_strategic_ranking"])
        print("THIRD_BATTERY_BEGIN",flush=True)
        for row in result["results"]:
            print("THIRD_BATTERY_RESULT "+json.dumps({
                "team":row["team"],"policy":row["best_tested_policy"],
                "modeled_utility":row["battery_utility_bounds"],
                "worst_policy_lower_bound":row["robust_tested_policy_lower_bound"],
                "resolved":row["resolved_cells"],"total":row["total_cells"],
                "unresolved":row["unresolved_reasons"],
                "scenarios":row["scenario_bounds"],
            },sort_keys=True),flush=True)
        print("THIRD_BATTERY_END",flush=True)


if __name__ == "__main__":
    unittest.main()

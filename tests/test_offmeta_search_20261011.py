"""October 11, 2026: reproducible sample-unseen anti-meta 3v3 experiment.

All opponent moves are hypothetical; no owner wins, roster, or private battle
records are included. Observational rarity means 0 sightings in a small
23-complete-team sample, NOT verified low global GBL usage.
Results are bounded simulator utilities, NOT live player win percentages.
"""
import json
import unittest

from countercurrent.catalog import Catalog
from countercurrent.experiments import experiment_request, source_pool
from countercurrent.validation import evaluate_frozen
from scripts.high_end_discovery_20261010 import (
    select_loadouts, DISCOVERY, HOLDOUT, case, team_key, b,
)

# Only source forms with ZERO appearances in the owner's Oct 10 sample.
# Do not mistake absence from 23 recorded teams for proven cup-wide rarity.
UNSEEN = [
    "serperior", "walrein", "drapion", "ferrothorn", "gligar",
    "malamar", "mandibuzz", "jumpluff", "miltank", "toxapex",
    "dewgong", "kingdra", "forretress", "emolga", "starmie",
    "dragalge", "raikou", "samurott", "goodra", "obstagoon",
    "guzzlord", "gligar_shadow", "serperior_shadow", "drapion_shadow",
]
T = b("talonflame","INCINERATE","FLAME_CHARGE","FLY")
Az = b("azumarill","BUBBLE","ICE_BEAM","PLAY_ROUGH")
C = b("clodsire","POISON_STING","EARTHQUAKE","STONE_EDGE")
BASE = [T,Az,C]
CONTROLS = [
    [b("magcargo","INCINERATE","OVERHEAT","ROCK_TOMB"),
     b("gligar","FURY_CUTTER","DIG","NIGHT_SLASH"),
     b("melmetal","THUNDER_SHOCK","DOUBLE_IRON_BASH","ROCK_SLIDE")],
    [b("feraligatr","SHADOW_CLAW","CRUNCH","HYDRO_CANNON"),
     b("corviknight","SAND_ATTACK","PAYBACK","SKY_ATTACK"),C],
    [C,b("jellicent","HEX","SHADOW_BALL","SURF"),
     b("melmetal","THUNDER_SHOCK","DOUBLE_IRON_BASH","DYNAMIC_PUNCH")],
    [b("sableye","SHADOW_CLAW","FOUL_PLAY","POWER_GEM"),
     b("empoleon","METAL_SOUND","FLASH_CANNON","HYDRO_CANNON"),
     b("typhlosion","EMBER","BLAST_BURN","OVERHEAT")],
]
UNSEEN_TRIOS = [
    ("ferrothorn","mandibuzz","walrein"),
    ("serperior","drapion","dewgong"),
    ("miltank","gligar","toxapex"),
    ("malamar","jumpluff","raikou"),
    ("dragalge","forretress","starmie"),
    ("kingdra","ferrothorn","emolga"),
    ("obstagoon","walrein","jumpluff"),
    ("serperior","goodra","miltank"),
    ("samurott","drapion","mandibuzz"),
    ("ferrothorn","toxapex","gligar"),
]

class UnseenAntiMetaExperiment(unittest.TestCase):
    def test_discovery_plus_frozen_holdout(self):
        catalog = Catalog.pinned()
        groups, census = source_pool(catalog)
        choices = select_loadouts(catalog, groups)
        loadouts = {}
        for opts in choices.values():
            for opt in opts:
                loadouts.setdefault(opt["species_id"], opt)
        unknown = [x for x in UNSEEN if x not in loadouts]
        self.assertGreaterEqual(len(UNSEEN)-len(unknown), 16)
        print("OFFMETA_UNAVAILABLE_SOURCE_IDS",json.dumps(unknown),flush=True)
        alternatives = []
        tags = {}
        registered = {team_key(BASE)}
        def add(team, kind):
            if len({m["species_id"] for m in team}) != 3:
                return
            key = team_key(team)
            if key in registered:
                return
            registered.add(key)
            alternatives.append(team)
            tags[key] = kind
        for team in CONTROLS:
            add(team, "previous_control")
        # Every available rarely observed form is tried in *two* distinct
        # established-team contexts; failures in one context don't exclude it.
        for species in UNSEEN:
            if species not in loadouts:
                continue
            o = loadouts[species]
            add([o,Az,C], "unseen_lead_with_familiar_backline")
            add([T,o,C], "unseen_pivot_with_familiar_core")
        # Whole-team off-meta combinations to avoid only testing one-slot edits.
        for names in UNSEEN_TRIOS:
            if all(x in loadouts for x in names):
                add([loadouts[x] for x in names], "three_unseen_forms")
        assert len(alternatives) < 150
        request = {
            "mode":"review", "format_id":"great-mega",
            "team":BASE, "alternatives":alternatives,
            "max_candidates":len(alternatives)+1, "search_seed":20261011,
            "scenarios":[case("offmeta_discovery_"+str(i),t)
                          for i,t in enumerate(DISCOVERY)],
            "own_policies":["protect_cheap"],
            "opponent_policies":["protect_cheap","pivot_first"],
            "seeds":[11], "max_turns":750, "max_battles":20000,
        }
        print("OFFMETA_COVERAGE",json.dumps({
            "unseen_species_tested":len(UNSEEN)-len(unknown),
            "unavailable":unknown,
            "unique_candidates":len(alternatives)+1,
            "opponent_scenarios":len(DISCOVERY),
            "source_only_released_and_modelable":True,
            "empirical_usage_probability_available":False,
        }),flush=True)
        discovery = experiment_request(catalog,request)
        print("OFFMETA_DISCOVERY_TOP15_BEGIN",flush=True)
        for row in discovery["results"][:15]:
            print("OFFMETA_DISCOVERY",json.dumps({
                "team":row["team"],
                "kind":tags.get(team_key(row["team"]),"baseline"),
                "utility":row["battery_utility_bounds"],
                "worst_opponent_policy_lower":row["robust_tested_policy_lower_bound"],
                "resolved":row["resolved_cells"],
                "total":row["total_cells"],
            },sort_keys=True),flush=True)
        print("OFFMETA_DISCOVERY_TOP15_END",flush=True)
        # Fixed, previously published, different synthetic opponents. Top 12
        # plus *all* control/baseline rows; no holdout-driven policy retuning.
        shortlisted=list(discovery["results"][:12])
        keys={row["team_id"] for row in shortlisted}
        for row in discovery["results"]:
            if (tags.get(team_key(row["team"]))=="previous_control"
                    or team_key(row["team"])==team_key(BASE)):
                if row["team_id"] not in keys:
                    shortlisted.append(row)
                    keys.add(row["team_id"])
        slim={**discovery, "results":shortlisted}
        holdout={
            "format_id":"great-mega",
            "scenarios":[case("offmeta_holdout_"+str(i),t)
                         for i,t in enumerate(HOLDOUT)],
            "opponent_policies":["protect_cheap","pivot_first",
                                 "post_charge_pivot"],
            "seeds":[31], "max_turns":750, "max_battles":20000,
        }
        frozen=evaluate_frozen(catalog,slim,holdout)
        print("OFFMETA_HOLDOUT_BEGIN",flush=True)
        for candidate,row in zip(shortlisted,
             frozen["results_in_frozen_discovery_order_not_test_ranked"]):
            print("OFFMETA_HOLDOUT",json.dumps({
                "team":candidate["team"],
                "kind":tags.get(team_key(candidate["team"]),"baseline"),
                "utility":row["battery_utility_bounds"],
                "worst_opponent_policy_lower":row["robust_tested_policy_lower_bound"],
                "resolved":row["resolved_cells"], "total":row["total_cells"],
                "unresolved":row["unresolved_reasons"],
            },sort_keys=True),flush=True)
        print("OFFMETA_HOLDOUT_END",flush=True)
        self.assertEqual(len(discovery["results"]),len(alternatives)+1)
        self.assertEqual(len(frozen["results_in_frozen_discovery_order_not_test_ranked"]),len(shortlisted))
        self.assertFalse(discovery["eligible_for_strategic_ranking"])

if __name__=="__main__":
    unittest.main()

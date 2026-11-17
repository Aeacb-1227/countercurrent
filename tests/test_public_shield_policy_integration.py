"""Whole-team public threat-shield comparison, caching and frozen strategies."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from countercurrent.catalog import Catalog
from countercurrent.experiment_cache import ExperimentCache
from countercurrent.experiments import experiment_request
from countercurrent.validation import evaluate_frozen


def specimen(species_id, fast, first, second):
    return {"species_id": species_id, "fast_move": fast,
            "charged_moves": [first, second]}


TEAM = [
    specimen("nidoqueen", "MUD_SLAP", "POISON_FANG", "EARTH_POWER"),
    specimen("tinkaton", "FAIRY_WIND", "GIGATON_HAMMER", "BULLDOZE"),
    specimen("cramorant", "PECK", "SURF", "FLY"),
]
OPPONENT = [
    specimen("melmetal", "THUNDER_SHOCK", "ROCK_SLIDE", "SUPER_POWER"),
    specimen("quagsire", "MUD_SHOT", "MUD_BOMB", "STONE_EDGE"),
    specimen("florges", "FAIRY_WIND", "CHILLING_WATER", "MOONBLAST"),
]


def request():
    return {
        "mode": "review",
        "format_id": "Mega Great public shield hypothesis",
        "ruleset_id": "mega_great_1500_v1",
        "team": TEAM,
        "max_candidates": 1,
        "scenarios": [{"id": "hypothetical-test-only", "basis": "hypothesis",
                       "team": OPPONENT}],
        "own_policies": ["shield_tree_matchup", "shield_tree_bank", "shield_tree_pressure"],
        "opponent_policies": ["shield_tree_matchup", "shield_tree_cheap"],
        "seeds": [0],
        "max_turns": 900,
    }


class PublicShieldWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def test_side_by_side_policy_battery_remains_reproducible_and_uncalibrated(self):
        with tempfile.TemporaryDirectory() as directory:
            with ExperimentCache(Path(directory) / "run.sqlite") as cache:
                one = experiment_request(self.catalog, request(), cache=cache)
                self.assertEqual(one["battery_cells"], 12)
                row = one["results"][0]
                self.assertEqual(set(row["policy_results"]), set(request()["own_policies"]))
                self.assertFalse(one["human_behavior_model_used"])
                self.assertFalse(one["eligible_for_strategic_ranking"])
                self.assertTrue(all(not x["result"]["eligible_for_strategic_ranking"]
                                    for x in row["cells"]))
                with patch("countercurrent.experiments.battle_cell",
                           side_effect=AssertionError("unexpected recomputation")):
                    second = experiment_request(self.catalog, request(), cache=cache)
                self.assertEqual(one["results"], second["results"])
                self.assertGreater(cache.hits, 0)

    def test_two_shield_reserve_variants_survive_complete_team_battery(self):
        raw = request()
        raw["own_policies"] = [
            "shield_tree_matchup", "shield_tree_bank", "shield_tree_bank_overfarm"
        ]
        with tempfile.TemporaryDirectory() as directory:
            with ExperimentCache(Path(directory) / "reserve.sqlite") as cache:
                experiment = experiment_request(self.catalog, raw, cache=cache)
                self.assertEqual(experiment["battery_cells"], 12)
                self.assertEqual(set(experiment["results"][0]["policy_results"]),
                                 set(raw["own_policies"]))
                self.assertEqual(experiment["results"][0]["total_cells"], 12)
                self.assertFalse(experiment["human_behavior_model_used"])
                self.assertFalse(experiment["eligible_for_strategic_ranking"])
                with patch("countercurrent.experiments.battle_cell",
                           side_effect=AssertionError("expected exact cache replay")):
                    replay = experiment_request(self.catalog, raw, cache=cache)
                self.assertEqual(experiment["results"], replay["results"])

    def test_frozen_public_threat_policy_is_not_reselected_on_holdout(self):
        raw = request()
        raw["own_policies"] = ["shield_tree_bank"]
        raw["opponent_policies"] = ["shield_tree_cheap"]
        discovery = experiment_request(self.catalog, raw)
        later = deepcopy(raw["scenarios"])
        later[0]["id"] = "new-heldout-hypothesis"
        later[0]["team"] = list(reversed(later[0]["team"]))
        held = evaluate_frozen(
            self.catalog, discovery,
            {"format_id": raw["format_id"], "scenarios": later,
             "opponent_policies": ["shield_tree_cheap"], "seeds": [0]}
        )
        self.assertFalse(held["policy_reselected_on_holdout"])
        self.assertEqual(held["results_in_frozen_discovery_order_not_test_ranked"][0]["best_tested_policy"],
                         "shield_tree_bank")


if __name__ == "__main__":
    unittest.main()

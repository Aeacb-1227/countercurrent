"""Counterplay policy survives native 3v3 frozen request, cache and holdout."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from countercurrent.catalog import Catalog
from countercurrent.experiment_cache import ExperimentCache
from countercurrent.experiments import experiment_request
from countercurrent.validation import evaluate_frozen


TEAM = [
    {"species_id": "quagsire", "fast_move": "MUD_SHOT",
     "charged_moves": ["MUD_BOMB", "STONE_EDGE"]},
    {"species_id": "melmetal", "fast_move": "THUNDER_SHOCK",
     "charged_moves": ["ROCK_SLIDE", "SUPER_POWER"]},
    {"species_id": "altaria", "fast_move": "DRAGON_BREATH",
     "charged_moves": ["SKY_ATTACK", "DRAGON_PULSE"]},
]
OPPONENT = [
    {"species_id": "melmetal", "fast_move": "THUNDER_SHOCK",
     "charged_moves": ["DOUBLE_IRON_BASH", "DYNAMIC_PUNCH"]},
    {"species_id": "clodsire", "fast_move": "POISON_STING",
     "charged_moves": ["EARTHQUAKE", "STONE_EDGE"]},
    {"species_id": "tinkaton", "fast_move": "FAIRY_WIND",
     "charged_moves": ["GIGATON_HAMMER", "BULLDOZE"]},
]


def request():
    return {
        "mode": "review",
        "format_id": "Great public counterplay hypothesis",
        "ruleset_id": "ordinary_great_1500_v1",
        "team": TEAM,
        "max_candidates": 1,
        "scenarios": [{"id": "public-adversarial-hypothesis",
                       "basis": "hypothesis", "team": OPPONENT}],
        "own_policies": ["public_counterplay", "team_reserve_pressure",
                         "public_threat_bank", "preserve_expensive"],
        "opponent_policies": ["public_counterplay", "protect_cheap"],
        "seeds": [0],
        "max_turns": 900,
    }


class CounterplayExperimentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def test_full_battery_caches_and_is_explicitly_not_calibrated(self):
        raw = request()
        with tempfile.TemporaryDirectory() as work:
            with ExperimentCache(Path(work) / "counterplay.sqlite") as cache:
                first = experiment_request(self.catalog, raw, cache=cache)
                self.assertEqual(first["battery_cells"], 8)
                row = first["results"][0]
                self.assertEqual(row["total_cells"], 8)
                self.assertIn("public_counterplay", row["policy_results"])
                self.assertFalse(first["eligible_for_strategic_ranking"])
                self.assertFalse(first["human_behavior_model_used"])
                with patch("countercurrent.experiments.battle_cell",
                           side_effect=AssertionError("cached cells recomputed")):
                    replay = experiment_request(self.catalog, raw, cache=cache)
                self.assertEqual(first["results"], replay["results"])
                self.assertGreater(cache.hits, 0)

    def test_forced_counterplay_policy_runs_through_the_experiment(self):
        raw = request()
        raw["own_policies"] = ["public_counterplay_forced"]
        raw["opponent_policies"] = ["protect_cheap"]
        report = experiment_request(self.catalog, raw)
        row = report["results"][0]
        self.assertEqual(row["total_cells"], row["resolved_cells"])
        self.assertIn("public_counterplay_forced", row["policy_results"])
        self.assertFalse(report["eligible_for_strategic_ranking"])

    def test_frozen_counterplay_does_not_select_a_new_policy_on_holdout(self):
        raw = request()
        raw["own_policies"] = ["public_counterplay"]
        raw["opponent_policies"] = ["protect_cheap"]
        discovery = experiment_request(self.catalog, raw)
        holdout = deepcopy(raw["scenarios"])
        holdout[0]["id"] = "heldout_reverse_order_hypothesis"
        holdout[0]["team"] = list(reversed(holdout[0]["team"]))
        eval_result = evaluate_frozen(
            self.catalog, discovery,
            {"format_id": raw["format_id"],
             "scenarios": holdout,
             "opponent_policies": ["protect_cheap"],
             "seeds": [0]},
        )
        self.assertFalse(eval_result["policy_reselected_on_holdout"])
        self.assertEqual(
            eval_result["results_in_frozen_discovery_order_not_test_ranked"][0]["best_tested_policy"],
            "public_counterplay",
        )


if __name__ == "__main__":
    unittest.main()

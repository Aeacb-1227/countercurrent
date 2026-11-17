"""Opt-in 45-second elapsed clock in the real full-team research entrypoint.

Synthetic durations are scenario assumptions, not calibrated animation lengths.
"""
import tempfile
import unittest
from pathlib import Path

from countercurrent.catalog import Catalog
from countercurrent.experiment_cache import ExperimentCache
from countercurrent.experiments import experiment_request


def member(species_id, fast, a, b):
    return {"species_id": species_id, "fast_move": fast, "charged_moves": [a, b]}


TEAM = [
    member("quagsire", "MUD_SHOT", "MUD_BOMB", "STONE_EDGE"),
    member("melmetal", "THUNDER_SHOCK", "ROCK_SLIDE", "SUPER_POWER"),
    member("altaria", "DRAGON_BREATH", "SKY_ATTACK", "DRAGON_PULSE"),
]


def request():
    return {
        "mode": "review", "format_id": "great-hypothesis",
        "team": TEAM, "max_candidates": 1, "max_turns": 3,
        "scenarios": [{"id": "synthetic-mirror", "team": TEAM, "basis": "hypothesis"}],
        "own_policies": ["shield_tree_cheap"],
        "opponent_policies": ["shield_tree_cheap"],
        "seeds": [0],
    }


class ExperimentElapsedClockTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def test_opt_in_research_input_preserved_and_uncertified(self):
        raw = request()
        raw["elapsed_clock_model"] = {
            "extra_ms_per_charge": 9000,
            "evidence_basis": "synthetic_sensitivity",
        }
        out = experiment_request(self.catalog, raw)
        self.assertEqual(out["elapsed_clock_model"]["extra_ms_per_charge"], 9000)
        self.assertEqual(out["elapsed_clock_model"]["evidence_basis"], "synthetic_sensitivity")
        self.assertIsNone(out["elapsed_clock_model"]["source_id"])
        self.assertFalse(out["elapsed_clock_calibrated_to_live_play"])
        self.assertFalse(out["eligible_for_strategic_ranking"])
        self.assertEqual(out["battery_cells"], 2)

    def test_time_model_isolated_in_cache_and_default_keeps_existing_path(self):
        with tempfile.TemporaryDirectory() as directory:
            with ExperimentCache(Path(directory) / "clock.sqlite3") as cache:
                normal = experiment_request(self.catalog, request(), cache=cache)
                prior_misses = cache.misses
                self.assertIsNone(normal["elapsed_clock_model"])
                simulated = request()
                simulated["elapsed_clock_model"] = {"extra_ms_per_charge": 9000}
                first = experiment_request(self.catalog, simulated, cache=cache)
                self.assertGreater(cache.misses, prior_misses)
                self.assertFalse(first["elapsed_clock_calibrated_to_live_play"])
                prior_hits = cache.hits
                second = experiment_request(self.catalog, simulated, cache=cache)
                self.assertEqual(second["results"], first["results"])
                self.assertGreater(cache.hits, prior_hits)
                another = request()
                another["elapsed_clock_model"] = {"extra_ms_per_charge": 10_000}
                experiment_request(self.catalog, another, cache=cache)
                self.assertGreater(cache.misses, prior_misses + 2)

    def test_invalid_animation_assumptions_rejected_before_battles(self):
        cases = [
            {"extra_ms_per_charge": True},
            {"extra_ms_per_charge": -1},
            {"extra_ms_per_charge": 1.5},
            {"extra_ms_per_charge": 121_000},
            {"extra_ms_per_charge": 7000, "evidence_basis": "confirmed"},
            {"extra_ms_per_charge": 7000, "evidence_basis": "timestamped_trace_pending_review"},
            {"extra_ms_per_charge": 7000, "unexpected": 3},
        ]
        for case in cases:
            with self.subTest(case=case):
                bad = request()
                bad["elapsed_clock_model"] = case
                with self.assertRaises(ValueError):
                    experiment_request(self.catalog, bad)


if __name__ == "__main__":
    unittest.main()

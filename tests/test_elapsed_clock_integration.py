"""Opt-in 45-second elapsed clock in the real full-team research entrypoint.

Synthetic durations are scenario assumptions, not calibrated animation lengths.
"""
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.experiment_cache import ExperimentCache
from countercurrent.experiments import battle_cell, experiment_request, parse_team
from countercurrent.execution_sensitivity import evaluate_execution
from countercurrent.validation import evaluate_frozen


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
        "own_policies": ["protect_cheap"],
        "opponent_policies": ["protect_cheap"],
        "seeds": [0],
    }


class ExperimentCmpTests(unittest.TestCase):
    def test_cell_preserves_explicit_cmp_order_on_lethal_mirror(self):
        catalog = Catalog.pinned()
        gengar = dict(species_id="gengar", fast_move="HEX", charged_moves=["SHADOW_BALL"],
                      level=18, ivs=[15, 15, 15])
        team = parse_team(catalog, [gengar, *TEAM[1:]])
        cpms = load_reference_cpm()
        for tie, expected in (("a", ["a"]), ("b", ["b"]), ("simultaneous", ["a", "b"])):
            with self.subTest(tie=tie):
                cell = battle_cell(catalog, team, team, "preserve_expensive",
                                   "preserve_expensive", 0, tie, 13, cpms)
                charges = [event.split(":")[0] for event in cell["events"] if ":SHADOW_BALL:" in event]
                self.assertEqual(charges, expected)


class ExperimentElapsedClockTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def test_opt_in_research_input_preserved_and_uncertified(self):
        raw = request()
        raw["max_battles"] = 1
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
        self.assertEqual(out["battery_cells"], 1)
        self.assertEqual([c["cmp_tie"] for c in out["results"][0]["cells"]], ["simultaneous"])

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
                self.assertEqual(cache.misses, prior_misses + 2)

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

    def test_frozen_runners_inherit_the_clock_and_reject_a_different_holdout_clock(self):
        raw = request()
        raw["elapsed_clock_model"] = {"extra_ms_per_charge": 9500}
        discovery = experiment_request(self.catalog, raw)
        holdout = dict(format_id=raw["format_id"], seeds=[0], max_battles=1,
                       opponent_policies=raw["opponent_policies"],
                       scenarios=[dict(id="other-order", team=list(reversed(TEAM)), basis="hypothesis")])
        with patch("countercurrent.experiments.battle_cell", wraps=battle_cell) as actual:
            result = evaluate_frozen(self.catalog, discovery, holdout)
        self.assertEqual(actual.call_count, 1)
        self.assertEqual(actual.call_args.kwargs["elapsed_clock_model"].extra_ms_per_charge, 9500)
        self.assertEqual(result["effective_holdout_request"]["elapsed_clock_model"], discovery["elapsed_clock_model"])
        evaluate_frozen(self.catalog, discovery, dict(holdout, elapsed_clock_model=raw["elapsed_clock_model"]))
        with self.assertRaisesRegex(ValueError, "clock model must match"):
            evaluate_frozen(self.catalog, discovery, dict(holdout, elapsed_clock_model={"extra_ms_per_charge": 0}))
        execution = {"profiles": [{"id": "ideal-inputs"}], "execution_seeds": [0], "max_cells": 2}
        with patch("countercurrent.execution_sensitivity.battle_cell", wraps=battle_cell) as actual:
            result = evaluate_execution(self.catalog, discovery, execution)
        self.assertEqual(actual.call_count, 2)
        self.assertTrue(all(call.kwargs["elapsed_clock_model"].extra_ms_per_charge == 9500
                            for call in actual.call_args_list))
        self.assertEqual(result["elapsed_clock_model"], discovery["elapsed_clock_model"])

    def test_frozen_holdout_rejects_explicit_copies_of_the_master_defaults(self):
        raw = request()
        raw.update(format_id="master", ruleset_id="ordinary_master_uncapped_v1")
        discovery = experiment_request(self.catalog, raw)
        renamed = deepcopy(raw["scenarios"][0])
        renamed["id"] = "restated-defaults"
        for row in renamed["team"]:
            row.update(ivs=[15, 15, 15], level=50)
        with self.assertRaisesRegex(ValueError, "exact discovery opponent"):
            evaluate_frozen(self.catalog, discovery, {"format_id": "master", "scenarios": [renamed]})

    def test_native_public_switch_rollout_accepts_an_elapsed_clock(self):
        raw = request()
        raw["elapsed_clock_model"] = {"extra_ms_per_charge": 9501}
        raw["own_policies"] = ["public_rollout_switch"]
        result = experiment_request(self.catalog, raw)
        self.assertEqual(result["elapsed_clock_model"]["extra_ms_per_charge"], 9501)
        cells = result["results"][0]["cells"]
        self.assertEqual(len(cells), 1)
        self.assertEqual(cells[0]["result"]["reason"], "turn_cap")


if __name__ == "__main__":
    unittest.main()

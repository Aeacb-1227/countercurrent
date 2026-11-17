"""Focused acceptance checks for the connected optimizer, using fictional cases."""
import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from countercurrent.adaptive_search import optimize_request
from countercurrent.catalog import Catalog
from countercurrent.validation import evaluate_frozen


def request():
    raw = json.loads((Path(__file__).resolve().parents[1] / "examples/review.json").read_text())
    raw.update(max_candidates=9, own_policies=["shield_tree_pressure"],
               opponent_policies=["shield_tree_cheap"], seeds=[0])
    return {"experiment": raw, "rounds": 3, "beam_width": 2}


class AdaptiveSearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def test_multiround_feedback_preserves_original_locks_and_full_battery(self):
        payload = request()
        payload["experiment"]["locked_slots"] = [0]
        before = copy.deepcopy(payload)
        progress = []
        result = optimize_request(self.catalog, payload, progress=lambda d, t: progress.append((d, t)))
        self.assertEqual(payload, before)
        self.assertEqual(len(result["results"]), 9)
        self.assertEqual(result["optimization"]["rounds_completed"], 3)
        self.assertEqual(result["battery_cells"], 18)
        self.assertEqual(result["optimization"]["cell_visits_including_cache_reuse"], 36)
        self.assertEqual(result["cache"]["misses"], 18)
        self.assertEqual(result["cache"]["hits"], 18)
        for row in result["results"]:
            self.assertEqual(row["team"][0], payload["experiment"]["team"][0])
            self.assertEqual(row["total_cells"], 2)
        self.assertIn(result["original_team_id"], [r["team_id"] for r in result["results"]])
        history = result["optimization"]["history"]
        self.assertEqual([h["retained_candidates"] for h in history], [3, 6, 9])
        scores = [(h["robust_lower_bound"], h["utility_bounds"][0]) for h in history]
        self.assertEqual(scores, sorted(scores))
        self.assertTrue(any(v["parent"] is not None for v in result["optimization"]["lineage"].values()))
        self.assertFalse(result["eligible_for_strategic_ranking"])
        self.assertEqual(progress[-1], (36, 36))

    def test_core_constraints_and_reproducibility_survive_later_mutations(self):
        payload = request()
        raw = payload["experiment"]
        anchor = {**raw.pop("team")[0], "ivs": [0, 15, 14], "slot": 1, "lock_moves": True}
        raw.update(mode="search", anchors=[anchor],
                   candidate_species=["quagsire", "melmetal", "altaria", "dunsparce"])
        a = optimize_request(self.catalog, payload)
        b = optimize_request(self.catalog, payload)
        self.assertEqual(a["results"], b["results"])
        self.assertEqual(a["optimization"], b["optimization"])
        self.assertIsNone(a["original_team_id"])
        for row in a["results"]:
            self.assertEqual(row["team"][1], {k: v for k, v in anchor.items() if k not in {"slot", "lock_moves"}})
            self.assertNotIn("paired_delta_bounds_vs_original_same_policy", row)

    def test_final_report_supports_frozen_later_evaluation(self):
        result = optimize_request(self.catalog, request())
        holdout = json.loads((Path(__file__).resolve().parents[1] / "examples/holdout.json").read_text())
        held = evaluate_frozen(self.catalog, result, holdout)
        self.assertEqual([r["best_tested_policy"] for r in result["results"]],
                         [r["best_tested_policy"] for r in held["results_in_frozen_discovery_order_not_test_ranked"]])
        self.assertFalse(held["policy_reselected_on_holdout"])

    def test_iv_only_torchic_anchor_survives_move_and_order_refinement(self):
        raw = dict(mode='search',format_id='little-hypothesis',
                   ruleset_id='ordinary_little_500_v1',max_candidates=12,
                   candidate_species=['torchic_shadow','bronzor','wynaut'],
                   anchors=[dict(species_id='torchic_shadow',ivs=[15,15,15])],
                   own_policies=['shield_tree_cheap'],opponent_policies=['shield_tree_cheap'],seeds=[0],
                   scenarios=[dict(id='hypothetical',basis='hypothesis',team=[
                       dict(species_id='bronzor',fast_move='TACKLE',charged_moves=['PAYBACK']),
                       dict(species_id='wynaut',fast_move='COUNTER',charged_moves=['MIRROR_COAT']),
                       dict(species_id='vulpix',fast_move='EMBER',charged_moves=['BODY_SLAM'])])])
        result = optimize_request(self.catalog,dict(experiment=raw,rounds=3,beam_width=3))
        self.assertEqual(result['optimization']['rounds_completed'],3)
        for row in result['results']:
            anchor=next(b for b in row['team'] if b['species_id']=='torchic_shadow')
            self.assertEqual(anchor['ivs'],[15,15,15])

    def test_budget_rejection_and_cancellation_do_not_start_battles(self):
        payload = request()
        payload["experiment"]["max_battles"] = 1
        with patch("countercurrent.experiments.battle_cell", side_effect=AssertionError("ran")):
            with self.assertRaisesRegex(ValueError, "exceeding"):
                optimize_request(self.catalog, payload)
            with self.assertRaises(InterruptedError):
                optimize_request(self.catalog, request(), cancelled=lambda: True)

    def test_fully_locked_team_stops_without_inventing_exhaustive_search(self):
        payload = request()
        payload["experiment"]["locked_slots"] = [0, 1, 2]
        result = optimize_request(self.catalog, payload)
        self.assertEqual(len(result["results"]), 1)
        self.assertEqual(result["optimization"]["stop_reason"], "no_new_candidate_within_proposal_budget")
        self.assertFalse(result["coverage"]["exhaustive_in_declared_modelable_pool"])

    def test_truncated_cells_keep_uncertainty_in_every_round(self):
        payload = request()
        payload["experiment"]["max_turns"] = 1
        result = optimize_request(self.catalog, payload)
        self.assertTrue(all(r["battery_utility_bounds"] == [0, 1] for r in result["results"]))

    def test_small_space_fits_total_allowance_and_runs_once_with_exact_budget(self):
        payload = request()
        raw = payload["experiment"]
        raw.update(mode="search", anchors=[{**b, "lock_moves": True} for b in raw.pop("team")],
                   candidate_species=["quagsire", "melmetal", "altaria"], max_candidates=9,
                   max_battles=12)
        from countercurrent.experiments import experiment_request
        expected = experiment_request(self.catalog, raw)
        result = optimize_request(self.catalog, payload)
        self.assertEqual({r["team_id"] for r in result["results"]}, {r["team_id"] for r in expected["results"]})
        self.assertEqual([r["battery_utility_bounds"] for r in result["results"]],
                         [r["battery_utility_bounds"] for r in expected["results"]])
        self.assertEqual(len(result["results"]), 6)
        self.assertTrue(result["coverage"]["exhaustive_in_declared_modelable_pool"])
        self.assertEqual(result["optimization"]["rounds_completed"], 1)
        self.assertEqual(result["optimization"]["stop_reason"], "declared_modelable_pool_exhausted")
        self.assertEqual(result["optimization"]["planned_cell_visit_bound"], 12)
        self.assertEqual(result["optimization"]["cell_visits_including_cache_reuse"], 12)
        raw["max_battles"] = 11
        with patch("countercurrent.experiments.battle_cell", side_effect=AssertionError("ran")):
            with self.assertRaisesRegex(ValueError, "exceeding"):
                optimize_request(self.catalog, payload)


if __name__ == "__main__":
    unittest.main()

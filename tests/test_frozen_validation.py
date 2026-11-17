import copy
import unittest

from countercurrent.catalog import Catalog
from countercurrent.experiments import experiment_request
from countercurrent.validation import evaluate_frozen, freeze_discovery

TEAM = [
    {"species_id": "quagsire", "fast_move": "MUD_SHOT", "charged_moves": ["AQUA_TAIL", "STONE_EDGE"]},
    {"species_id": "melmetal", "fast_move": "THUNDER_SHOCK", "charged_moves": ["ROCK_SLIDE", "SUPER_POWER"]},
    {"species_id": "altaria", "fast_move": "DRAGON_BREATH", "charged_moves": ["SKY_ATTACK", "DRAGON_PULSE"]},
]


class FrozenValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def discovery(self):
        return experiment_request(self.catalog, {"mode": "review", "format_id": "great-hypothesis",
                                  "team": TEAM, "max_candidates": 2,
                                  "scenarios": [{"id": "training-mirror", "basis": "hypothesis", "team": TEAM}],
                                  "own_policies": ["shield_tree_cheap", "shield_tree_expensive"],
                                  "opponent_policies": ["shield_tree_cheap"], "seeds": [0]})

    def heldout(self):
        return {"format_id": "great-hypothesis", "scenarios": [
                    {"id": "unseen-order", "team": list(reversed(TEAM)), "basis": "hypothesis"}],
                "seeds": [1], "opponent_policies": ["shield_tree_overfarm"]}

    def test_holdout_never_reselects_policies_or_ranks_test_teams(self):
        discovery = self.discovery()
        result = evaluate_frozen(self.catalog, discovery, self.heldout())
        rows = result["results_in_frozen_discovery_order_not_test_ranked"]
        self.assertEqual([r["team_id"] for r in rows], [r["team_id"] for r in discovery["results"]])
        self.assertEqual([r["best_tested_policy"] for r in rows], [r["best_tested_policy"] for r in discovery["results"]])
        self.assertTrue(all(len(r["policy_results"]) == 1 for r in rows))
        self.assertFalse(result["policy_reselected_on_holdout"])
        self.assertFalse(result["eligible_for_strategic_ranking"])
        self.assertFalse(result["declared_evidence_split"]["declarations_complete"])

    def test_same_test_scenario_or_different_format_refused(self):
        discovery = self.discovery()
        for key, value in [("format_id", "other"), ("scenarios", discovery["request"]["scenarios"])]:
            request = self.heldout()
            request[key] = value
            with self.assertRaises(ValueError):
                evaluate_frozen(self.catalog, discovery, request)

    def test_renaming_training_team_cannot_make_it_a_holdout(self):
        discovery = self.discovery()
        request = self.heldout()
        copy_team = copy.deepcopy(TEAM)
        # Charged slot order is not a distinct modeled scenario.
        copy_team[0]["charged_moves"].reverse()
        request["scenarios"][0]["team"] = copy_team
        request["scenarios"][0]["weight"] = 5
        with self.assertRaisesRegex(ValueError, "renaming"):
            evaluate_frozen(self.catalog, discovery, request)

    def test_progress_counts_battery_cells_across_frozen_teams(self):
        calls = []
        report = evaluate_frozen(self.catalog, self.discovery(), self.heldout(),
                                 progress=lambda done, total: calls.append((done, total)))
        expected = len(report["results_in_frozen_discovery_order_not_test_ranked"]) * 2
        self.assertEqual(calls, [(i, expected) for i in range(1, expected + 1)])

    def test_stale_source_refused(self):
        discovery = self.discovery()
        discovery["dependencies"]["engine_sha256"] = "stale"
        with self.assertRaisesRegex(ValueError, "stale"):
            freeze_discovery(self.catalog, discovery)

    def test_declared_creator_or_reupload_overlap_refused(self):
        discovery = self.discovery()
        evidence = {"date": "2026-10-09", "battle_id": "one", "recording_id": "recording-1",
                    "creator_id": "creator-a", "duplicate_group_ids": ["copy-1"]}
        discovery["request"]["scenarios"][0]["evidence"] = evidence
        from countercurrent.experiment_cache import digest
        discovery["run_id"] = digest({"request": discovery["request"], "dependencies": discovery["dependencies"]})
        for field in ("creator_id", "duplicate_group_ids", "recording_id", "battle_id"):
            test = self.heldout()
            test_evidence = {"date": "2026-10-10", "battle_id": "two", "recording_id": "recording-2",
                             "creator_id": "creator-b", "duplicate_group_ids": ["copy-2"]}
            test_evidence[field] = evidence[field]
            test["scenarios"][0]["evidence"] = test_evidence
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "overlap"):
                evaluate_frozen(self.catalog, discovery, test)

    def test_declared_holdout_dates_must_be_strictly_later(self):
        discovery = self.discovery()
        discovery["request"]["scenarios"][0]["evidence"] = {
            "date": "2026-10-09", "battle_id": "a", "recording_id": "a", "creator_id": "a"}
        from countercurrent.experiment_cache import digest
        discovery["run_id"] = digest({"request": discovery["request"], "dependencies": discovery["dependencies"]})
        request = self.heldout()
        request["scenarios"][0]["evidence"] = {
            "date": "2026-10-09", "battle_id": "b", "recording_id": "b", "creator_id": "b"}
        with self.assertRaisesRegex(ValueError, "strictly later"):
            evaluate_frozen(self.catalog, discovery, request)


if __name__ == "__main__":
    unittest.main()

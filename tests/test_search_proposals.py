from collections import Counter
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
from random import Random
import unittest
from unittest.mock import patch

from countercurrent.adaptive_search import optimize_request, satisfies
from countercurrent.catalog import Catalog
from countercurrent.coverage_history import continuation_request
from countercurrent.experiments import parse_team, team_json
from countercurrent.guided_search import guided_request
from countercurrent.search_proposals import neighborhood, recombine, select_parents


ROOT = Path(__file__).resolve().parents[1]


class SearchProposalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()
        cls.raw = json.loads((ROOT / "examples/review.json").read_text())
        cls.parent = parse_team(cls.catalog, cls.raw["team"])

    def test_neighborhood_explores_joint_moves_and_orders_with_source_valid_builds(self):
        parent = (replace(self.parent[0], ivs=(0, 15, 14)), *self.parent[1:])
        neighbors = neighborhood(self.catalog, parent, parent, [], [], Random(3), limit=400)
        self.assertLessEqual(len(neighbors), 400)
        self.assertEqual(len({team for team, _ in neighbors}), len(neighbors))
        self.assertNotIn(parent, [team for team, _ in neighbors])
        self.assertEqual({kind for _, kind in neighbors}, {"neighborhood_order", "neighborhood_fast", "neighborhood_charged", "neighborhood_loadout"})
        for team, kind in neighbors:
            parse_team(self.catalog, team_json(team))
            if kind == "neighborhood_order":
                self.assertEqual(set(team), set(parent))
            else:
                changed = [(a, b) for a, b in zip(parent, team) if a != b]
                self.assertEqual(len(changed), 1)
                before, after = changed[0]
                self.assertEqual(before.species_id, after.species_id)
                self.assertEqual(before.ivs, after.ivs)
                if kind == "neighborhood_loadout":
                    self.assertNotEqual(before.fast_move, after.fast_move)
                    self.assertNotEqual(before.charged_moves, after.charged_moves)

    def test_constraints_are_applied_before_local_proposal_allocation(self):
        anchors = [{**self.raw["team"][0], "slot": 0, "lock_moves": True},
                   {"species_id": self.parent[1].species_id, "slot": 1,
                    "fast_move": self.parent[1].fast_move,
                    "charged_moves": [self.parent[1].charged_moves[0]]}]
        candidates = neighborhood(self.catalog, self.parent, self.parent, anchors, [2], Random(4), limit=40)
        self.assertTrue(candidates)
        for team, _ in candidates:
            self.assertTrue(satisfies(team, self.parent, anchors, [2]))
            self.assertEqual(team[0], self.parent[0])
            self.assertEqual(team[2], self.parent[2])
        self.assertEqual(neighborhood(self.catalog, self.parent, self.parent, [], [0, 1, 2], Random(4), limit=40), [])
        with self.assertRaises(InterruptedError):
            neighborhood(self.catalog, self.parent, self.parent, [], [], Random(4), limit=40, cancelled=lambda: True)

    def test_recombination_can_make_interacting_edits_and_reject_duplicate_species(self):
        alternative = parse_team(self.catalog, [
            {**self.raw["team"][0], "charged_moves": [self.catalog.species[self.parent[0].species_id]["chargedMoves"][0]]},
            self.raw["team"][2], self.raw["team"][1]])
        parents = [self.parent, alternative]
        novel = []
        for seed in range(60):
            child, donors = recombine(self.catalog, parents, Random(seed))
            self.assertEqual(len(donors), 3)
            if child is not None:
                parse_team(self.catalog, team_json(child))
                self.assertTrue(set(child) <= set(self.parent) | set(alternative))
                if child not in parents and len(set(donors)) > 1:
                    novel.append(child)
        self.assertTrue(novel)
        duplicate_parent = (self.parent[0], self.parent[0], self.parent[2])
        self.assertIsNone(recombine(self.catalog, [duplicate_parent], Random(0))[0])

    def test_parent_beam_keeps_leader_and_distinct_compositions(self):
        replacement = self.catalog.species["dunsparce"]
        extra = {"species_id": "dunsparce", "fast_move": replacement["fastMoves"][0],
                 "charged_moves": [replacement["chargedMoves"][0]]}
        rows = [{"team_id": str(i), "team": team_json(team)} for i, team in enumerate(
            [self.parent, tuple(reversed(self.parent)), (self.parent[0], self.parent[2], self.parent[1])])]
        rows.append({"team_id": "distinct", "team": [*team_json(self.parent[:2]), extra]})
        parents = select_parents(self.catalog, rows, 3)
        self.assertEqual(parents[0], self.parent)
        self.assertTrue(any("dunsparce" in [b.species_id for b in team] for team in parents))
        self.assertEqual(len(parents), 3)

    def test_real_search_records_local_and_interacting_edits_without_losing_battery(self):
        raw = deepcopy(self.raw)
        raw.pop("team")
        raw.update(mode="search", max_candidates=64, max_turns=1, sampling="balanced",
                   candidate_species=["quagsire", "melmetal", "altaria", "dunsparce"],
                   own_policies=["shield_tree_cheap"], opponent_policies=["shield_tree_cheap"], seeds=[0])
        payload = {"experiment": raw, "rounds": 3, "beam_width": 4, "proposal_strategy": "mixed"}
        before = deepcopy(payload)
        report = optimize_request(self.catalog, payload)
        self.assertEqual(payload, before)
        self.assertEqual(len(report["results"]), 64)
        self.assertEqual(report["optimization"]["proposal_strategy"], "mixed")
        counts = Counter(kind for row in report["results"] for kind in [row["search_lineage"]["kind"]])
        self.assertTrue(any(kind.startswith("neighborhood_") for kind in counts))
        self.assertGreater(counts["recombination"], 0)
        self.assertGreater(counts["restart"], 0)
        self.assertEqual(report["request"]["scenarios"], raw["scenarios"])
        self.assertTrue(all(row["battery_utility_bounds"] == [0, 1] for row in report["results"]))
        for row in report["results"]:
            lineage = row["search_lineage"]
            if lineage["kind"] == "recombination":
                for pid in [lineage["parent"], *lineage.get("other_parents", [])]:
                    self.assertIn(pid, report["optimization"]["lineage"])

    def test_invalid_strategy_is_rejected_and_guided_strategy_does_not_change_opponents(self):
        with patch("countercurrent.experiments.battle_cell", side_effect=AssertionError("ran")):
            with self.assertRaisesRegex(ValueError, "proposal_strategy"):
                optimize_request(self.catalog, {"experiment": self.raw, "proposal_strategy": True})
        raw = deepcopy(self.raw)
        raw.update(max_turns=1, max_candidates=3)
        raw.pop("scenarios")
        payload = {"experiment": raw, "rounds": 2, "scenario_count": 1}
        random = guided_request(self.catalog, {**payload, "proposal_strategy": "random"})
        mixed = guided_request(self.catalog, {**payload, "proposal_strategy": "mixed"})
        self.assertEqual(random["request"]["scenarios"], mixed["request"]["scenarios"])
        self.assertEqual(mixed["optimization"]["proposal_strategy"], "mixed")

    def test_coverage_continuation_allows_search_strategy_changes_only(self):
        raw = deepcopy(self.raw)
        raw.pop("team")
        raw.update(mode="search", max_candidates=1, max_turns=1,
                   candidate_species=["quagsire", "melmetal", "altaria", "dunsparce"])
        payload = {"experiment": raw, "rounds": 2, "proposal_strategy": "random"}
        previous = optimize_request(self.catalog, payload)
        effective = continuation_request(self.catalog, {**payload, "proposal_strategy": "mixed"}, previous)
        self.assertEqual(effective["proposal_strategy"], "mixed")
        changed = deepcopy(effective)
        changed["experiment"]["seeds"] = [17]
        with self.assertRaisesRegex(ValueError, "same declared"):
            continuation_request(self.catalog, changed, previous)

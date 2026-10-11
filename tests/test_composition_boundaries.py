"""Regression boundaries for competitive composition primitives."""
import unittest

from countercurrent.policy_evaluator import PolicyResult
from countercurrent.team_optimizer import TeamCandidate
from countercurrent.team_search import generate_mutations


class CompositionBoundaryTests(unittest.TestCase):
    def test_scored_policy_result_is_separate_from_action_decision(self):
        result = PolicyResult(score=0.6, uncertainty=0.1)
        self.assertEqual((result.score, result.uncertainty), (0.6, 0.1))

    def test_replacing_species_updates_explicit_team_order(self):
        original = TeamCandidate(("A", "B", "C"), order=("B", "A", "C"))
        mutated = list(generate_mutations(original, ["D"]))
        self.assertEqual(len(mutated), 3)
        self.assertIn(TeamCandidate(("A", "D", "C"), order=("D", "A", "C")), mutated)
        self.assertTrue(all(len(set(x.members)) == 3 for x in mutated))

    def test_species_mutations_never_copy_old_species_moves(self):
        original = TeamCandidate(("A", "B", "C"),
                                 movesets=(("f1", "c1"), ("f2", "c2"), ("f3", "c3")))
        with self.assertRaisesRegex(ValueError, "explicit legal moves"):
            list(generate_mutations(original, ["D"]))


if __name__ == "__main__":
    unittest.main()

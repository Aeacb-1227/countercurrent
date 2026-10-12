from itertools import permutations
import unittest
from unittest.mock import Mock

from countercurrent.moveset_search import generate_moveset_mutations
from countercurrent.order_search import reorder_team
from countercurrent.team_optimizer import TeamCandidate, evaluate_teams, generate_teams


class SearchPrimitiveBoundaryTests(unittest.TestCase):
    def test_every_move_slot_reuses_all_iterator_alternatives(self):
        alternatives = ["C", "D", "C"]
        expected = list(generate_moveset_mutations("species", ("A", "B"), alternatives))
        actual = list(generate_moveset_mutations("species", ("A", "B"), iter(alternatives)))
        self.assertEqual(actual, expected)
        self.assertEqual({(m.slot, m.replacement_move) for m in actual}, {(0, "C"), (0, "D"), (1, "C"), (1, "D")})

    def test_order_preserves_exact_member_multiplicities(self):
        with self.assertRaises(ValueError):
            reorder_team(("a", "a", "b"), ("a", "b", "b"))
        for order in set(permutations(("a", "a", "b"))):
            self.assertEqual(reorder_team(("a", "a", "b"), order), order)
        for team in (("a", "b"), ("a", "a", "b", "b")):
            with self.assertRaises(ValueError):
                reorder_team(team, ("a", "a", "b"))

    def test_zero_team_limit_never_consumes_the_candidate_pool(self):
        def no_work():
            raise AssertionError("Zero limit must do no enumeration")
            yield
        self.assertEqual(list(generate_teams(no_work(), limit=0)), [])
        self.assertEqual(len(list(generate_teams(["a", "b", "c"], limit=1))), 1)
        self.assertEqual(len(list(generate_teams(["a", "b", "c"]))), 6)

    def test_invalid_team_and_result_limits_are_not_interpreted_as_slices(self):
        for value in (-1, True, 1.5, "2"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    list(generate_teams(["a", "b", "c"], limit=value))
                with self.assertRaises(ValueError):
                    evaluate_teams([], [], Mock(), top_n=value)

    def test_zero_result_limit_does_not_call_the_evaluator_or_consume_inputs(self):
        evaluator = Mock(side_effect=AssertionError("No results requested"))
        def no_work():
            raise AssertionError("No inputs should be consumed")
            yield TeamCandidate(("a", "b", "c"))
        self.assertEqual(evaluate_teams(no_work(), no_work(), evaluator, top_n=0), [])
        evaluator.assert_not_called()

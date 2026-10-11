import unittest

from countercurrent.benchmark import compare_strategies


class BenchmarkTests(unittest.TestCase):
    def test_comparison_uses_same_scenarios(self):
        result = compare_strategies(
            {
                "countercurrent": [1, 2, -1],
                "baseline": [0, 1, -2],
            }
        )
        self.assertEqual(result[0].name, "countercurrent")
        self.assertEqual(result[0].games, 3)


if __name__ == "__main__":
    unittest.main()

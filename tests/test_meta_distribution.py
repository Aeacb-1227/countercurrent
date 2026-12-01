import unittest

from countercurrent.meta_distribution import MetaDistribution, MetaEntry


class MetaDistributionTests(unittest.TestCase):
    def test_rejects_nonfinite_or_negative_weights(self):
        for bad in (-1, float("inf"), float("nan")):
            with self.subTest(bad=bad):
                with self.assertRaisesRegex(ValueError, "nonnegative"):
                    MetaDistribution((MetaEntry("a", 2), MetaEntry("b", bad))).normalized()

    def test_preserves_proportions_even_if_the_raw_sum_overflows(self):
        entries = MetaDistribution((MetaEntry("a", 1.6e308, "synthetic"), MetaEntry("b", 8e307))).normalized()
        self.assertEqual(entries, (MetaEntry("a", 2 / 3, "synthetic"), MetaEntry("b", 1 / 3)))

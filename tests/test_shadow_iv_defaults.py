import unittest

from countercurrent.catalog import Catalog, load_reference_cpm, representative_stats
from countercurrent.cli import make_parser, run
from countercurrent.matchup_ivs import compare_ivs, static_matchup


class ShadowIVDefaultTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned(); cls.cpms = load_reference_cpm()

    def static(self, *, reverse=False, **kwargs):
        a, b = self.catalog.species['machamp_shadow'], self.catalog.species['wigglytuff']
        fast, rival_fast = 'COUNTER', 'CHARM'
        if reverse: a, b, fast, rival_fast = b, a, rival_fast, fast
        return static_matchup(representative_stats(a, self.cpms), a,
            representative_stats(b, self.cpms), b, catalog=self.catalog,
            focal_fast=fast, opponent_fast=rival_fast, **kwargs)

    def test_default_shadow_form_applies_damage_factors_to_both_directions(self):
        actual = self.static()
        self.assertEqual((actual['outgoing_fast_damage'], actual['incoming_fast_damage']), (14, 21))
        self.assertTrue(actual['focal_shadow']); self.assertFalse(actual['opponent_shadow'])
        self.assertEqual(actual, self.static(focal_shadow=None))
        self.assertEqual(actual['shadow_status_basis']['focal'], 'source_metadata')

    def test_opponent_shadow_is_inferred_per_exact_form(self):
        actual = self.static(reverse=True)
        self.assertEqual((actual['outgoing_fast_damage'], actual['incoming_fast_damage']), (21, 14))
        self.assertFalse(actual['focal_shadow']); self.assertTrue(actual['opponent_shadow'])

    def test_explicit_nonshadow_override_is_preserved_and_disclosed(self):
        actual = self.static(focal_shadow=False)
        self.assertEqual((actual['outgoing_fast_damage'], actual['incoming_fast_damage']), (12, 18))
        self.assertFalse(actual['focal_shadow'])
        self.assertEqual(actual['shadow_status_basis']['focal'], 'explicit_override')
        for bad in (0, 1, 'false', []):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.static(focal_shadow=bad)

    def test_iv_scan_handles_normal_and_shadow_opponents_independently(self):
        report = compare_ivs(self.catalog, 'machamp_shadow', opponents=('machamp',),
                            focal_fast='COUNTER', min_ivs=(15, 15, 15), opponent_min_ivs=(15, 15, 15), top_n=1)
        self.assertTrue(report['focal_shadow'])
        self.assertEqual(report['shadow_override_assumptions'], {'focal': None, 'opponent': None})
        for row in report['opponent_scenarios']:
            self.assertEqual(row['baseline']['opponent_shadow'], row['species_id'] == 'machamp_shadow')
            self.assertTrue(row['baseline']['focal_shadow'])

    def test_cli_defaults_infer_source_and_both_explicit_override_directions_work(self):
        args = ['compare-ivs', 'machamp_shadow', '--focal-fast', 'COUNTER',
                '--min-ivs', '15/15/15', '--opponent-min-ivs', '15/15/15', '--top', '1']
        parser = make_parser()
        self.assertIsNone(parser.parse_args(args).shadow)
        self.assertIsNone(parser.parse_args(args).opponent_shadow)
        self.assertTrue(run(args)['focal_shadow'])
        self.assertFalse(run(args + ['--no-shadow'])['focal_shadow'])
        self.assertTrue(parser.parse_args(args + ['--shadow']).shadow)
        self.assertFalse(parser.parse_args(args + ['--no-opponent-shadow']).opponent_shadow)


if __name__ == '__main__':
    unittest.main()

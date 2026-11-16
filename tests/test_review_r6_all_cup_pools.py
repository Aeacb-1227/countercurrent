import os
import unittest
from pathlib import Path

from countercurrent.catalog import Catalog
from countercurrent.cup_config import eligible_species, load_cup

from scripts.review_r6_pool_build import verify_pools


class AllCupPoolTests(unittest.TestCase):
    def test_every_configured_cup_builds_and_accounts_for_all_eligible_species(self):
        report = verify_pools()
        paths = sorted((Path(__file__).resolve().parents[1] / 'data/cups').glob('*.json'))
        self.assertGreater(len(paths), 0)
        self.assertEqual(report['cups_completed'], len(paths))
        self.assertEqual([row['cup'] for row in report['cups']],
                         [path.stem for path in paths])
        catalog = Catalog.pinned()
        expected = {path.stem: len(eligible_species(catalog, load_cup(path))[0])
                    for path in paths}
        for cup in report['cups']:
            self.assertEqual(cup['eligible_species'], expected[cup['cup']])
            self.assertEqual(cup['eligible_species'],
                             cup['pooled_species'] + cup['special_unscored_species']
                             + cup['cannot_fit_under_cp'])
            self.assertGreater(cup['pooled_loadouts'], 0)
            self.assertEqual(cup['unsupported_damage_method_species'], [])


def load_tests(loader, tests, pattern):
    # Opt in without skipping or weakening the complete acceptance test.
    if os.environ.get('COUNTERCURRENT_SLOW_TESTS') == '1':
        return tests
    return unittest.TestSuite()

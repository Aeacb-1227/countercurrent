import unittest

from countercurrent.catalog import Catalog, battle_stats, best_legal_level, cpm_for, load_reference_cpm
from countercurrent.trait_index import search_traits


class StatTraitInputBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()
        cls.cpms = load_reference_cpm()

    def test_nonfinite_and_oversized_levels_fail_before_index_conversion(self):
        for level in (float('nan'), float('inf'), float('-inf'), 10 ** 400):
            with self.subTest(level=level), self.assertRaisesRegex(ValueError, 'finite'):
                cpm_for(level, self.cpms)

    def test_malformed_ivs_cannot_be_interpreted_as_dictionary_keys(self):
        p = self.catalog.species['altaria']
        for ivs in (None, 15, '015', {0: 15, 1: 15, 2: 15}, {0, 1, 2}):
            with self.subTest(ivs=ivs), self.assertRaisesRegex(ValueError, 'IVs'):
                battle_stats(p, ivs, 20, self.cpms)
        self.assertEqual(battle_stats(p, [0, 1, 2], 20, self.cpms),
                         battle_stats(p, (0, 1, 2), 20, self.cpms))

    def test_frozen_statistics_do_not_retain_a_mutable_ivs_alias(self):
        ivs = [0, 1, 2]
        stats = battle_stats(self.catalog.species['altaria'], ivs, 20, self.cpms)
        original_hash = hash(stats)
        ivs[0] = 15
        self.assertEqual(stats.ivs, (0, 1, 2))
        self.assertEqual(hash(stats), original_hash)

    def test_level_bounds_and_cap_types_fail_with_domain_errors(self):
        p = self.catalog.species['altaria']
        invalid = [dict(cp_cap=x) for x in (True, '1500', 1500.5, float('nan'), float('inf'))]
        invalid += [dict(max_level=x) for x in (True, '50', float('nan'), float('inf'), 10 ** 400)]
        invalid += [dict(min_level=x) for x in (True, '1', float('nan'), float('-inf'))]
        for kwargs in invalid:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                best_legal_level(p, (0, 1, 2), self.cpms, **kwargs)

    def test_malformed_trait_arrays_are_validated_before_missing_count(self):
        for field in ('require_species_traits', 'require_loadout_traits'):
            missing = 'max_missing_' + field.removeprefix('require_')
            for selector in (None, 7, False, {'resists_ghost': True}):
                with self.subTest(field=field, selector=selector), self.assertRaisesRegex(ValueError, 'arrays'):
                    search_traits(self.catalog, {field: selector, missing: 0})


if __name__ == '__main__':
    unittest.main()

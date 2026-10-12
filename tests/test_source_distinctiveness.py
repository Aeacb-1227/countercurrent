import unittest

from countercurrent.catalog import Catalog
from countercurrent.source_distinctiveness import source_distinctiveness


class SourceDistinctivenessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def test_typing_census_covers_every_form_once_including_unreleased(self):
        report = source_distinctiveness(self.catalog, include_peer_ids=True)
        ids = [sid for group in report['typing_groups']
               for sid in group['users']['all_source']['form_ids']]
        self.assertEqual(sorted(ids), sorted(self.catalog.species))
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(report['typing_census_complete'])
        self.assertFalse(report['optimizer_eligibility_changed'])
        self.assertEqual(report['battles_run'], 0)

    def test_shadow_forms_do_not_inflate_species_count_and_scope_is_explicit(self):
        report = source_distinctiveness(self.catalog, species_id='bibarel', include_peer_ids=True)
        users = report['species']['typing']['users']['source_released_nonmega']
        self.assertEqual(users['distinct_pokedex_species_count'], 1)
        self.assertGreater(users['form_count'], 1)
        self.assertIn('bibarel', users['form_ids'])
        self.assertIn('bibarel_shadow', users['form_ids'])

    def test_exact_loadout_peers_match_direct_full_catalog_scan(self):
        report = source_distinctiveness(self.catalog, species_id='ledian', fast_move='ROLLOUT',
            charged_moves=['DYNAMIC_PUNCH', 'ACROBATICS'], include_peer_ids=True)
        row = report['loadouts'][0]
        expected = sorted(sid for sid, p in self.catalog.species.items()
                          if 'ROLLOUT' in p['fastMoves'] and
                          {'DYNAMIC_PUNCH', 'ACROBATICS'} <= set(p['chargedMoves']))
        self.assertEqual(row['users']['all_source']['form_ids'], expected)
        self.assertEqual(row['charged_moves'], ['ACROBATICS', 'DYNAMIC_PUNCH'])
        self.assertEqual(report['declared_loadouts_returned'], 1)
        self.assertFalse(report['all_declared_one_and_two_charge_loadouts_returned'])

    def test_unfiltered_form_query_retains_all_single_and_double_charge_sets(self):
        report = source_distinctiveness(self.catalog, species_id='electrode_hisuian')
        p = self.catalog.species['electrode_hisuian']
        n = len(set(p['chargedMoves']))
        self.assertEqual(len(report['loadouts']), len(set(p['fastMoves'])) * n * (n + 1) // 2)
        self.assertTrue(report['all_declared_one_and_two_charge_loadouts_returned'])
        self.assertEqual(report['species']['defensive_multipliers']['ground'], 1.0)
        self.assertTrue(all('form_ids' not in row['users']['all_source']
                            for row in report['loadouts']))

    def test_invalid_queries_fail_explicitly_and_large_space_is_not_truncated(self):
        bad = [dict(species_id=[]), dict(fast_move='ROLLOUT'), dict(include_peer_ids=1),
               dict(species_id='ledian', fast_move='SHADOW_CLAW'),
               dict(species_id='ledian', charged_moves={'ACROBATICS': True}),
               dict(species_id='ledian', charged_moves=['ACROBATICS', 'ACROBATICS']),
               dict(species_id='ledian', charged_moves=['SHADOW_BALL']),
               dict(species_id='smeargle')]
        for query in bad:
            with self.subTest(query=query), self.assertRaises(ValueError):
                source_distinctiveness(self.catalog, **query)


if __name__ == '__main__':
    unittest.main()

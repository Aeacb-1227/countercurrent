"""Source equipment coverage must not recompute identical reference specimens."""
import unittest
from unittest.mock import patch
from countercurrent.catalog import Catalog
from countercurrent.experiments import source_pool, representative_stats


class SourcePoolStatReuseTests(unittest.TestCase):
    def test_all_legal_kits_share_reference_calculation_without_pruning(self):
        catalog=Catalog.pinned()
        with patch('countercurrent.experiments.representative_stats', wraps=representative_stats) as reference:
            pool,census=source_pool(catalog,['quagsire'])
        self.assertGreater(len(next(iter(pool.values()))),10)
        self.assertEqual(reference.call_count,1)
        self.assertEqual(census[0]['source_loadouts'],census[0]['modelable_loadouts'])
        self.assertEqual(source_pool(catalog,['quagsire']),(pool,census))

    def test_reuse_never_survives_a_new_or_changed_catalog_call(self):
        catalog=Catalog.pinned()
        source_pool(catalog,['quagsire'])
        catalog.species['quagsire']['baseStats']['hp'] += 10
        with patch('countercurrent.experiments.representative_stats', wraps=representative_stats) as reference:
            source_pool(catalog,['quagsire'])
        self.assertEqual(reference.call_count,1)

    def test_malformed_reference_is_classified_without_an_unhashable_cache_key(self):
        catalog=Catalog.pinned()
        catalog.species['quagsire']['defaultIVs']['cp1500']=[[20],0,0,0]
        pool,census=source_pool(catalog,['quagsire'])
        self.assertFalse(pool)
        self.assertEqual(census[0]['modelable_loadouts'],0)
        self.assertEqual(sum(census[0]['exceptions'].values()),census[0]['source_loadouts'])

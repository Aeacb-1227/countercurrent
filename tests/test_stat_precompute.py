"""Actual 4096-IV pinned-source stat partition and cache tests, not battle scores."""
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
import json
import sqlite3
import tempfile
import unittest

from countercurrent.catalog import Catalog, best_legal_level, load_reference_cpm
from countercurrent.stat_precompute import (
    StatCache, compute_partition, audit_completeness, partition_digest,
    cached_legal_spreads,
    SPREADS_PER_FORM,
)


class PrecomputedStatCacheTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()
        cls.cpms = load_reference_cpm()

    def test_every_iv_is_accounted_for_with_exact_game_stats(self):
        species = self.catalog.species["cramorant"]
        part = compute_partition(species, self.cpms, cp_cap=1500)
        self.assertEqual(part.examined, 4096)
        self.assertEqual(part.species_id, "cramorant")
        self.assertEqual(len({tuple(row[:3]) for row in part.cells}),4096)
        self.assertEqual(sum(len(row)==8 for row in part.cells),part.eligible)
        for ivs in ((0,0,0),(0,15,15),(3,11,14),(15,15,15)):
            row = part.cells[ivs[0]*256 + ivs[1]*16 + ivs[2]]
            exact = best_legal_level(species, ivs, self.cpms, cp_cap=1500)
            if exact is None:
                self.assertEqual(row, (*ivs, None))
            else:
                self.assertEqual(row, (*ivs, exact.level, exact.cp,
                                       exact.attack, exact.defense, exact.hp))

    def test_cache_hit_and_scoped_invalidations(self):
        species = self.catalog.species["melmetal"]
        other = self.catalog.species["cramorant"]
        with tempfile.TemporaryDirectory() as tmp:
            cache = StatCache(Path(tmp)/"stats.sqlite3")
            first,status = cache.get_or_compute(species,self.cpms)
            self.assertEqual(status,"computed")
            second,status = cache.get_or_compute(species,self.cpms)
            self.assertEqual(status,"verified_integrity_cache_hit")
            self.assertEqual(first,second)
            self.assertEqual(first.cells_sha256,second.cells_sha256)
            self.assertIsNone(cache.lookup(other,self.cpms))
            stats_other,_=cache.get_or_compute(other,self.cpms)
            changed = deepcopy(species)
            changed["baseStats"]["atk"] += 1
            self.assertNotEqual(partition_digest(species,self.cpms),
                                partition_digest(changed,self.cpms))
            self.assertIsNone(cache.lookup(changed,self.cpms))
            newer,status=cache.get_or_compute(changed,self.cpms)
            self.assertEqual(status,"computed")
            self.assertNotEqual(first.dependencies_sha256,newer.dependencies_sha256)
            self.assertEqual(cache.lookup(other,self.cpms),stats_other)
            self.assertIsNone(cache.lookup(changed,self.cpms,cp_cap=2500))
            self.assertIsNone(cache.lookup(changed,self.cpms,max_level=49.5))
            altered_cpms = list(self.cpms)
            altered_cpms[0] *= .99
            self.assertIsNone(cache.lookup(changed,tuple(altered_cpms)))

    def test_cached_spread_filter_preserves_explicit_iv_and_level_floors(self):
        species=self.catalog.species["cramorant"]
        with tempfile.TemporaryDirectory() as tmp:
            cache=StatCache(Path(tmp)/"stats.sqlite3")
            part,_=cache.get_or_compute(species,self.cpms,cp_cap=1500)
            selected=cached_legal_spreads(
                part,species,self.cpms,cp_cap=1500,
                min_ivs=(10,10,10),min_level=20.)
            expected=tuple(
                best_legal_level(species,(a,b,c),self.cpms,
                                 cp_cap=1500,min_level=20.)
                for a in range(10,16) for b in range(10,16)
                for c in range(10,16))
            expected=tuple(x for x in expected if x is not None)
            self.assertEqual(selected,expected)
            with self.assertRaisesRegex(ValueError,"incompatible"):
                cached_legal_spreads(part,self.catalog.species["melmetal"],
                                     self.cpms,cp_cap=1500)
            with self.assertRaisesRegex(ValueError,"incompatible"):
                cached_legal_spreads(part,species,self.cpms,cp_cap=2500)
            with self.assertRaisesRegex(ValueError,"Minimum level"):
                cached_legal_spreads(part,species,self.cpms,
                                     min_level=51.)

    def test_cache_corruption_rejected_not_mistaken_for_complete(self):
        species = self.catalog.species["melmetal"]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"stats.sqlite3"
            cache = StatCache(path)
            cache.get_or_compute(species,self.cpms)
            with sqlite3.connect(path) as db:
                db.execute("UPDATE stat_partitions SET compressed_json=?",
                           (b"corrupted",))
            with self.assertRaisesRegex(ValueError,"Corrupt stat partition"):
                cache.lookup(species,self.cpms)

    def test_global_audit_never_calls_a_single_form_full_coverage(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache=StatCache(Path(tmp)/"stats.sqlite3")
            empty=audit_completeness(self.catalog,self.cpms,cache)
            self.assertEqual(empty["cached_forms"],0)
            self.assertEqual(empty["source_forms"],len(self.catalog.species))
            self.assertFalse(empty["strategic_rankings_available"])
            cache.get_or_compute(self.catalog.species["melmetal"],self.cpms)
            partial=audit_completeness(self.catalog,self.cpms,cache)
            self.assertEqual(partial["cached_forms"],1)
            self.assertEqual(partial["total_cached_iv_cells"],4096)
            self.assertEqual(len(partial["missing_or_stale_forms"]),
                             len(self.catalog.species)-1)
            self.assertEqual(partial["status"],
                             "source_stat_partitions_incomplete")

    def test_source_level_floor_above_max_is_ineligible_not_skipped(self):
        pokemon=deepcopy(self.catalog.species["cramorant"])
        pokemon["levelFloor"]=30
        part=compute_partition(pokemon,self.cpms,cp_cap=1500,max_level=20)
        self.assertEqual(part.examined,4096)
        self.assertEqual(part.eligible,0)
        self.assertTrue(all(len(row)==4 and row[3] is None for row in part.cells))

    def test_shedinja_hp_fix_invalidates_only_affected_cached_stats(self):
        # Historical v1 SHA includes dex but incorrectly pinned every
        # Shedinja spread to 10 HP; do not read those now-stale cached cells.
        from hashlib import sha256
        from countercurrent.stat_precompute import ALGORITHM_VERSION
        def legacy_digest(p):
            original = {
                "algorithm": "stat-cell-v1",
                "species_id": p["speciesId"],
                "base_stats": p["baseStats"],
                "level_floor": p.get("levelFloor", 1),
                "dex": p.get("dex"),
                "cpms": self.cpms,
            }
            blob = json.dumps(original, ensure_ascii=False, sort_keys=True,
                              separators=(",", ":"), allow_nan=False).encode("utf-8")
            return sha256(blob).hexdigest()

        shedinja = self.catalog.species["shedinja"]
        cramorant = self.catalog.species["cramorant"]
        self.assertNotEqual(partition_digest(shedinja, self.cpms),
                            legacy_digest(shedinja))
        self.assertEqual(partition_digest(cramorant, self.cpms),
                         legacy_digest(cramorant))
        part = compute_partition(shedinja, self.cpms)
        row = part.cells[15 * 256 + 15 * 16 + 15]
        self.assertEqual(row[:3], (15, 15, 15))
        self.assertEqual(row[-1], 13)

    def test_invalid_parameters_are_rejected(self):
        p=self.catalog.species["melmetal"]
        for bad in (True,0,1.5,"1500"):
            with self.subTest(cap=bad):
                with self.assertRaises(ValueError):
                    compute_partition(p,self.cpms,cp_cap=bad)
        for bad in (True,0,55.5,32.3,float("nan")):
            with self.subTest(level=bad):
                with self.assertRaises(ValueError):
                    compute_partition(p,self.cpms,max_level=bad)


if __name__ == "__main__":
    unittest.main()

from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
import zlib

from countercurrent.catalog import Catalog, load_reference_cpm
from countercurrent.stat_precompute import StatCache, compute_partition, _validate_cells


class StatCacheNumericBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.species = Catalog.pinned().species['cramorant']
        cls.cpms = load_reference_cpm()
        cls.partition = compute_partition(cls.species, cls.cpms)

    def edited(self, index, value):
        cells = [list(row) for row in self.partition.cells]
        cells[0][index] = value
        return cells

    def test_nonfinite_and_invalid_level_cells_fail_even_with_matching_payload_hash(self):
        cases = [(3, x) for x in (0, 51, 20.25, float('nan'), float('inf'))]
        cases += [(index, x) for index in (5, 6)
                  for x in (float('nan'), float('inf'), float('-inf'))]
        with tempfile.TemporaryDirectory() as directory:
            cache = StatCache(Path(directory) / 'stats.sqlite3')
            cache.save(self.partition)
            for index, value in cases:
                with self.subTest(index=index, value=value):
                    # A checksum proves matching bytes, not valid numeric semantics.
                    payload = json.dumps(self.edited(index, value)).encode()
                    with closing(sqlite3.connect(cache.path)) as db, db:
                        db.execute('UPDATE stat_partitions SET compressed_json=?, cells_sha256=?',
                                   (zlib.compress(payload), sha256(payload).hexdigest()))
                    with self.assertRaisesRegex(ValueError, 'stat cell'):
                        cache.lookup(self.species, self.cpms)

    def test_source_floor_is_enforced_separately_from_half_level_grid(self):
        cells = self.edited(3, 5)
        with self.assertRaisesRegex(ValueError, 'stat cell'):
            _validate_cells(cells, 1500, self.partition.eligible, max_level=50, min_level=20)

    def test_boolean_ivs_and_counts_cannot_stand_in_for_integers(self):
        with self.assertRaisesRegex(ValueError, 'IV triple'):
            _validate_cells(self.edited(0, False), 1500, self.partition.eligible, max_level=50)
        with self.assertRaisesRegex(ValueError, 'eligible count'):
            _validate_cells(self.partition.cells, 1500, True, max_level=50)


if __name__ == '__main__':
    unittest.main()

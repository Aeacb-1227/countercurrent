from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from countercurrent.cup_config import load_cup
from countercurrent.exhaustive_search import _identity, _open_cache


class CMPCacheTests(unittest.TestCase):
    def test_pre_seed_change_cache_is_rejected_without_deleting_rows(self):
        root = Path(__file__).resolve().parents[1]
        cup = load_cup(root / 'data/cups/open-great-league.json')
        with patch('countercurrent.exhaustive_search.CACHE_VERSION', 'exhaustive-duel-5'):
            old_identity = _identity(cup, [], [])
        new_identity = _identity(cup, [], [])
        self.assertNotEqual(new_identity, old_identity)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'scores.sqlite'
            db = _open_cache(path, old_identity)
            db.close()
            with self.assertRaisesRegex(ValueError, 'choose a new --output-dir'):
                _open_cache(path, new_identity)
            preserved = _open_cache(path, old_identity)
            self.assertEqual(preserved.execute("SELECT v FROM meta WHERE k = 'identity'").fetchone()[0],
                             old_identity)
            preserved.close()

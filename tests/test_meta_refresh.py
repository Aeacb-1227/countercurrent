from pathlib import Path
import tempfile
import unittest

from countercurrent.meta_refresh import meta_status, update_meta


FIXTURES = Path(__file__).resolve().parents[1] / "tests/fixtures/sync"


class MetaRefreshTests(unittest.TestCase):
    def test_offline_update_writes_real_snapshots_and_status_timestamp(self):
        with tempfile.TemporaryDirectory() as tmp:
            empty = meta_status(tmp)
            self.assertIsNone(empty["last_updated"])
            result = update_meta(tmp, league="great", offline=True, input_dir=FIXTURES, season=28)
            self.assertTrue(result["ok"], result)
            self.assertFalse(result["promotes_pinned_catalog"])
            self.assertTrue(result["last_updated"])
            status = meta_status(tmp)
            self.assertTrue(status["cache_present"])
            self.assertEqual(status["last_updated"], result["last_updated"])
            self.assertTrue(any(row.get("source") == "pokeminers" for row in status["sources"]))

    def test_offline_update_without_inputs_fails_instead_of_faking_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = update_meta(tmp, league="great", offline=True)
            self.assertFalse(result["ok"])
            self.assertTrue(result["error"])
            self.assertFalse(result["promotes_pinned_catalog"])

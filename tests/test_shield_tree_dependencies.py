"""Rankings invalidate results without expanding the durable job hash schema."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from countercurrent.catalog import Catalog
from countercurrent.experiment_cache import dependencies, engine_fingerprint
from countercurrent.app import Application


class ShieldTreeDependencyTests(unittest.TestCase):
    def test_rankings_are_in_engine_hash_not_a_fourth_job_dependency(self):
        catalog = Catalog.pinned()
        deps = dependencies(catalog)
        self.assertEqual(set(deps), {'catalog_sha256', 'cpm_sha256', 'engine_sha256'})
        read = Path.read_bytes
        def changed(path):
            value = read(path)
            return value + b'\n' if path.name == 'rankings-great-overall-2026-11-16.json' else value
        with patch.object(Path, 'read_bytes', changed):
            self.assertNotEqual(engine_fingerprint(), deps['engine_sha256'])
        self.assertTrue(all(len(v) == 64 for v in deps.values()))

    def test_service_can_save_and_reload_job_with_rankings_dependency(self):
        # A malformed request still has to persist before execution rejects it.
        with tempfile.TemporaryDirectory() as directory:
            service = Application(directory)
            try:
                identifier = service.submit({'mode': 'bogus'})['job_id']
            finally:
                service.close()
            restored = Application(directory)
            try:
                self.assertEqual(restored.job(identifier)['submitted_dependencies'],
                                 dependencies(restored.catalog))
            finally:
                restored.close()

"""Hosted Postgres job history must keep a submitted job readable across polls."""
from pathlib import Path
import tempfile
import unittest

from countercurrent.app import Application
from countercurrent.catalog import Catalog
from countercurrent.job_history import PostgresJobHistory, read_history, timestamp
from countercurrent.shared_store import database_url


ID = 'c' * 24
MISSING = 'd' * 24


def record(identifier=ID, status='queued'):
    return {'schema_version': 1, 'job_id': identifier, 'status': status, 'done': 0, 'total': None,
            'result': {'fixture': True} if status == 'complete' else None,
            'error': None if status in ('queued', 'running', 'complete') else 'Fixture failed',
            'cancel_requested': False,
            'operation': {'request': {'mode': 'fixture'}, 'discovery': None, 'guided': False,
                          'optimize': False, 'infer_kind': False, 'execution': False},
            'submitted_dependencies': {k: '0' * 64 for k in ('catalog_sha256', 'cpm_sha256', 'engine_sha256')},
            'created_at': timestamp(), 'updated_at': timestamp(), 'resume_of': None}


@unittest.skipUnless(database_url(), 'DATABASE_URL is required for Postgres job-history checks')
class PostgresJobHistoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()
        cls.url = database_url()

    def setUp(self):
        import psycopg
        with psycopg.connect(self.url) as connection:
            connection.execute('DROP TABLE IF EXISTS jobs')
            connection.execute('DROP TABLE IF EXISTS job_schema')
            connection.commit()

    def test_saved_job_is_immediately_visible_to_another_connection(self):
        store = PostgresJobHistory(self.url)
        try:
            row = record(status='complete')
            store.save(row, new=True)
            self.assertEqual(store.get(ID), row)
            self.assertEqual(read_history(Path('/tmp/unused-jobs.sqlite3'), ID)['job_id'], ID)
            with self.assertRaisesRegex(ValueError, 'Unknown or deleted job'):
                store.get(MISSING)
        finally:
            store.close()

    def test_second_writer_cannot_recover_or_interrupt_live_jobs(self):
        first = PostgresJobHistory(self.url)
        try:
            first.save(record(status='running'), new=True)
            with self.assertRaisesRegex(ValueError, 'already owns'):
                PostgresJobHistory(self.url)
            self.assertEqual(first.get(ID)['status'], 'running')
        finally:
            first.close()

    def test_submitted_job_survives_memory_eviction_and_process_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            app = Application(directory, catalog=self.catalog)
            try:
                self.assertIsInstance(app.history, PostgresJobHistory)
                jid = app.submit({'mode': 'bogus'})['job_id']
                immediate = app.job(jid)
                self.assertIn(immediate['status'], {'queued', 'running', 'failed'})
                app.jobs.pop(jid, None)
                restored = app.job(jid)
                self.assertEqual(restored['job_id'], jid)
                self.assertNotEqual(restored.get('error'), 'Unknown or deleted job')
            finally:
                app.close()
            restarted = Application(directory, catalog=self.catalog)
            try:
                row = restarted.job(jid)
                self.assertEqual(row['job_id'], jid)
                self.assertIn(row['status'], {'failed', 'interrupted', 'cancelled', 'complete'})
                with self.assertRaisesRegex(ValueError, 'Unknown or deleted job'):
                    restarted.job(MISSING)
            finally:
                restarted.close()


if __name__ == '__main__':
    unittest.main()

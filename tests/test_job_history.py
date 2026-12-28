from contextlib import closing, redirect_stdout, redirect_stderr
from io import StringIO
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from countercurrent.experiment_cache import digest
from countercurrent.job_history import JobHistory, main, read_history, timestamp


ID = 'a' * 24


def record(identifier=ID, status='queued', *, cancelled=False):
    return {'schema_version': 1, 'job_id': identifier, 'status': status, 'done': 0, 'total': None,
            'result': {'fixture': True} if status == 'complete' else None,
            'error': None if status in ('queued', 'running', 'complete') else 'Fixture failed',
            'cancel_requested': cancelled,
            'operation': {'request': {'mode': 'fixture'}, 'discovery': None, 'guided': False,
                          'optimize': False, 'infer_kind': False, 'execution': False},
            'submitted_dependencies': {k: '0' * 64 for k in ('catalog_sha256', 'cpm_sha256', 'engine_sha256')},
            'created_at': timestamp(), 'updated_at': timestamp(), 'resume_of': None}


class JobHistoryTests(unittest.TestCase):
    def test_roundtrip_readonly_snapshot_and_private_permissions(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'jobs.sqlite3'; store = JobHistory(path)
            try:
                row = record(status='complete'); store.save(row, new=True)
                self.assertEqual(store.get(ID), row)
                self.assertEqual(read_history(path, ID), row)
                self.assertNotIn('result', read_history(path)['jobs'][0])
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                self.assertEqual(path.with_suffix('.lock').stat().st_mode & 0o777, 0o600)
            finally:
                store.close()

    def test_writer_lease_prevents_another_server_recovering_live_work(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'jobs.sqlite3'; first = JobHistory(path)
            try:
                with self.assertRaisesRegex(ValueError, 'already owns'):
                    JobHistory(path)
                first.save(record())
                self.assertEqual(first.get(ID)['status'], 'queued')
            finally:
                first.close()
            second = JobHistory(path); second.close()

    def test_recovery_preserves_inputs_and_progress_and_marks_active_work_explicitly(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'jobs.sqlite3'; first = JobHistory(path)
            running = record(status='running'); running.update(done=3, total=10)
            first.save(running); first.save(record('b' * 24, cancelled=True)); first.close()
            second = JobHistory(path)
            try:
                rows, diagnostics = second.recover()
                self.assertFalse(diagnostics)
                self.assertEqual(second.get(ID)['status'], 'interrupted')
                self.assertEqual(second.get(ID)['done'], 3)
                self.assertEqual(second.get(ID)['operation'], running['operation'])
                self.assertEqual(second.get('b' * 24)['status'], 'cancelled')
            finally:
                second.close()

    def test_corrupt_record_is_isolated_and_raw_bytes_are_retained(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'jobs.sqlite3'; store = JobHistory(path)
            try:
                store.save(record(ID)); store.save(record('b' * 24, status='complete'))
                with closing(sqlite3.connect(path)) as connection, connection:
                    connection.execute('UPDATE jobs SET payload=? WHERE job_id=?', ('broken', ID))
                rows, diagnostics = store.records()
                self.assertEqual([r['job_id'] for r in rows], ['b' * 24])
                self.assertEqual(diagnostics[0]['job_id'], ID)
                with self.assertRaises(ValueError): store.get(ID)
                self.assertEqual(len(read_history(path)['diagnostics']), 1)
                with closing(sqlite3.connect(path)) as connection, connection:
                    self.assertEqual(connection.execute('SELECT payload FROM jobs WHERE job_id=?', (ID,)).fetchone()[0], 'broken')
            finally:
                store.close()

    def test_valid_checksum_does_not_excuse_invalid_state_or_schema(self):
        with tempfile.TemporaryDirectory() as directory:
            store = JobHistory(Path(directory) / 'jobs.sqlite3')
            try:
                for fields in ({'done': True}, {'status': []}, {'schema_version': 2},
                               {'status': 'complete', 'result': None}, {'submitted_dependencies': {}},
                               {'created_at': '2026-10-12'}, {'cancel_requested': 'yes'}):
                    row = {**record(), **fields}
                    with self.subTest(fields=fields), self.assertRaises(ValueError): store.save(row)
                row = record(); row['done'] = True
                with closing(sqlite3.connect(store.path)) as connection, connection:
                    connection.execute('INSERT INTO jobs VALUES (?, ?, ?)', (ID, json.dumps(row), digest(row)))
                with self.assertRaises(ValueError): store.get(ID)
            finally:
                store.close()

    def test_new_id_collision_and_active_delete_cannot_destroy_saved_work(self):
        with tempfile.TemporaryDirectory() as directory:
            store = JobHistory(Path(directory) / 'jobs.sqlite3')
            try:
                row = record(); store.save(row, new=True)
                with self.assertRaises(sqlite3.IntegrityError): store.save(record(), new=True)
                self.assertEqual(store.get(ID), row)
                with self.assertRaisesRegex(ValueError, 'active job'): store.delete(ID)
                store.save(record(status='cancelled')); store.delete(ID)
                with self.assertRaisesRegex(ValueError, 'Unknown or deleted job'): store.get(ID)
            finally:
                store.close()

    def test_cli_export_is_explicit_private_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); store = JobHistory(root / 'jobs.sqlite3')
            row = record(status='complete'); store.save(row); store.close()
            target = root / 'export'
            with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                self.assertEqual(main(['--data-dir', directory, '--job', ID, '--export-dir', str(target)]), 0)
                self.assertEqual(main(['--data-dir', directory, '--job', ID, '--export-dir', str(target)]), 1)
            self.assertEqual(json.loads((target / 'job.json').read_text()), row)
            self.assertEqual(json.loads((target / 'report.json').read_text()), row['result'])
            self.assertEqual((target / 'job.json').stat().st_mode & 0o777, 0o600)

    def test_future_database_version_releases_lease_on_failed_open(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'jobs.sqlite3'; store = JobHistory(path); store.close()
            with closing(sqlite3.connect(path)) as connection, connection:
                connection.execute('UPDATE job_schema SET version=2')
            for _ in range(2):
                with self.assertRaisesRegex(ValueError, 'database version'): JobHistory(path)


if __name__ == '__main__':
    unittest.main()

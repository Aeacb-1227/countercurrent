from copy import deepcopy
from contextlib import redirect_stdout
from io import StringIO
import http.client
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from countercurrent.app import Application, make_server
from countercurrent.catalog import Catalog
from countercurrent.experiment_cache import dependencies
from countercurrent.job_history import JobHistory

ROOT = Path(__file__).resolve().parents[1]


def request():
    raw = json.loads((ROOT / 'examples/review.json').read_text())
    raw.update(max_candidates=1, alternatives=[], own_policies=['shield_tree_cheap'],
               opponent_policies=['shield_tree_cheap'], seeds=[0])
    return raw


def wait_job(app, jid):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        row = app.job(jid)
        if row['status'] not in ('queued', 'running'):
            return row
        time.sleep(.01)
    raise AssertionError('Job did not reach terminal state')


class DurableJobTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def test_real_completed_result_survives_restart_and_public_result_mutation(self):
        with tempfile.TemporaryDirectory() as directory:
            app = Application(directory, catalog=self.catalog)
            jid = app.submit(request())['job_id']; result = wait_job(app, jid)
            self.assertEqual(result['status'], 'complete', result['error'])
            original = deepcopy(result['result'])
            result['result']['results'].clear()
            self.assertEqual(app.job(jid)['result'], original)
            app.close(); restored = Application(directory, catalog=self.catalog)
            try:
                self.assertEqual(restored.job(jid)['result'], original)
                self.assertEqual(restored.job_history()['jobs'][0]['job_id'], jid)
                self.assertNotIn('result', restored.job_history()['jobs'][0])
            finally:
                restored.close()

    def test_in_memory_retention_cannot_expire_saved_jobs(self):
        with tempfile.TemporaryDirectory() as directory:
            app = Application(directory, catalog=self.catalog)
            try:
                ids = []
                for _ in range(15):
                    jid = app.submit({'mode': 'bogus'})['job_id']; wait_job(app, jid); ids.append(jid)
                self.assertLessEqual(len(app.jobs), 12)
                self.assertEqual(app.job(ids[0])['status'], 'failed')
                self.assertEqual(len(app.job_history()['jobs']), 15)
            finally:
                app.close()
            self.assertEqual(app.job(ids[0])['status'], 'failed')

    def test_closed_submission_never_leaves_orphan_jobs(self):
        with tempfile.TemporaryDirectory() as directory:
            app = Application(directory, catalog=self.catalog); app.close()
            before = len(app.jobs)
            with self.assertRaisesRegex(ValueError, 'shutting down'):
                app.submit(request())
            self.assertEqual(len(app.jobs), before)
            self.assertEqual(app.job_history()['jobs'], [])

    def test_changed_live_dependencies_reject_submission_before_persisting_work(self):
        with tempfile.TemporaryDirectory() as directory:
            app = Application(directory, catalog=self.catalog)
            try:
                altered = {**app.loaded_dependencies, 'engine_sha256': '0' * 64}
                with patch('countercurrent.app.dependencies', return_value=altered):
                    with self.assertRaisesRegex(ValueError, 'restart before submitting'):
                        app.submit(request())
                self.assertEqual(app.job_history()['jobs'], [])
            finally:
                app.close()

    def test_restart_marks_abandoned_running_job_and_explicit_resume_creates_linked_attempt(self):
        with tempfile.TemporaryDirectory() as directory:
            app = Application(directory, catalog=self.catalog)
            jid = app.submit({'mode': 'bogus'})['job_id']; wait_job(app, jid); app.close()
            store = JobHistory(Path(directory) / 'jobs.sqlite3')
            row = store.get(jid)
            row.update(status='running', error=None, operation={**row['operation'], 'request': request()}, done=1, total=2)
            store.save(row); store.close()
            restarted = Application(directory, catalog=self.catalog)
            try:
                previous = restarted.job(jid)
                self.assertEqual(previous['status'], 'interrupted')
                self.assertEqual(previous['done'], 1)
                new_id = restarted.resume_job(jid)['job_id']
                resumed = wait_job(restarted, new_id)
                self.assertEqual(resumed['status'], 'complete', resumed['error'])
                self.assertEqual(resumed['resume_of'], jid)
                self.assertEqual(restarted.job(jid)['status'], 'interrupted')
                with self.assertRaisesRegex(ValueError, 'Only failed'):
                    restarted.resume_job(new_id)
            finally:
                restarted.close()

    def test_changed_dependencies_prevent_resume_but_not_historical_read(self):
        with tempfile.TemporaryDirectory() as directory:
            app = Application(directory, catalog=self.catalog)
            try:
                jid = app.submit({'mode': 'bogus'})['job_id']; wait_job(app, jid)
                row = app.history.get(jid); row['submitted_dependencies']['engine_sha256'] = '0' * 64
                app.history.save(row)
                with self.assertRaisesRegex(ValueError, 'changed engine/data'):
                    app.resume_job(jid)
            finally:
                app.close()
            restarted = Application(directory, catalog=self.catalog)
            self.assertEqual(restarted.job(jid)['status'], 'failed'); restarted.close()

    def test_queued_inputs_are_snapshotted_and_cancellation_is_persisted(self):
        entered, release = threading.Event(), threading.Event()
        def blocked(catalog, raw, **kwargs):
            entered.set(); release.wait(timeout=5)
            if kwargs['cancelled'](): raise InterruptedError('Fixture cancelled')
            return {'captured': deepcopy(raw)}
        with tempfile.TemporaryDirectory() as directory, patch('countercurrent.app.run_request', side_effect=blocked):
            app = Application(directory, catalog=self.catalog)
            try:
                raw = {'fixture': ['original']}; running = app.submit(raw)['job_id']
                self.assertTrue(entered.wait(timeout=5)); raw['fixture'][0] = 'changed'
                queued = app.submit({'fixture': 'queued'})['job_id']
                app.cancel_job(queued)
                self.assertEqual(app.history.get(queued)['status'], 'cancelled')
                self.assertTrue(app.history.get(queued)['cancel_requested'])
                release.set()
                self.assertEqual(wait_job(app, running)['result']['captured']['fixture'], ['original'])
                self.assertEqual(wait_job(app, queued)['status'], 'cancelled')
            finally:
                release.set(); app.close()

    def test_shutdown_persists_queued_cancellation_and_releases_writer_lease(self):
        entered = threading.Event()
        def cancellable(catalog, raw, **kwargs):
            entered.set()
            deadline = time.monotonic() + 5
            while not kwargs['cancelled']() and time.monotonic() < deadline: time.sleep(.01)
            raise InterruptedError('Stopped by shutdown')
        with tempfile.TemporaryDirectory() as directory, patch('countercurrent.app.run_request', side_effect=cancellable):
            app = Application(directory, catalog=self.catalog)
            running = app.submit({'fixture': 'first'})['job_id']; self.assertTrue(entered.wait(timeout=5))
            queued = app.submit({'fixture': 'second'})['job_id']; app.close()
            restored = Application(directory, catalog=self.catalog)
            try:
                self.assertEqual(restored.job(running)['status'], 'cancelled')
                self.assertEqual(restored.job(queued)['status'], 'cancelled')
            finally:
                restored.close()

    def test_actual_process_death_releases_lease_and_recovers_queued_history(self):
        with tempfile.TemporaryDirectory() as directory:
            child = """import os, sys
from countercurrent.app import Application
app = Application(sys.argv[1])
app.executor.submit(lambda: __import__('time').sleep(5))
job = app.submit({'mode': 'bogus'})
print(job['job_id'], flush=True)
os._exit(0)
"""
            result = subprocess.run([sys.executable, '-c', child, directory], cwd=ROOT,
                                    capture_output=True, text=True, timeout=10, check=True)
            jid = result.stdout.strip()
            app = Application(directory, catalog=self.catalog)
            try:
                self.assertEqual(app.job(jid)['status'], 'interrupted')
            finally:
                app.close()

    def test_saved_parent_id_runs_holdout_and_execution_without_reuploading_parent(self):
        with tempfile.TemporaryDirectory() as directory:
            app = Application(directory, catalog=self.catalog)
            parent = app.submit(request())['job_id']; wait_job(app, parent); app.close()
            app = Application(directory, catalog=self.catalog)
            try:
                held = json.loads((ROOT / 'examples/holdout.json').read_text())
                job = app.call('/api/holdout', {'discovery_job_id': parent, 'request': held})['job_id']
                self.assertEqual(wait_job(app, job)['status'], 'complete')
                execution = {'profiles': [{'id': 'zero'}], 'execution_seeds': [0]}
                job = app.call('/api/execution-sensitivity',
                               {'discovery_job_id': parent, 'request': execution})['job_id']
                result = wait_job(app, job)
                self.assertEqual(result['status'], 'complete', result['error'])
                self.assertEqual(result['result']['teams_in_frozen_discovery_order'][0]['profiles'][0]['paired_delta_bounds_vs_ideal'], [0, 0])
                with self.assertRaisesRegex(ValueError, 'exactly one'):
                    app.call('/api/holdout', {'discovery': {}, 'discovery_job_id': parent, 'request': held})
            finally:
                app.close()

    def test_authenticated_api_lists_restored_jobs_resumes_and_deletes_terminal_history(self):
        with tempfile.TemporaryDirectory() as directory:
            app = Application(directory, catalog=self.catalog)
            jid = app.submit({'mode': 'bogus'})['job_id']; wait_job(app, jid); app.close()
            app = Application(directory, catalog=self.catalog); server = make_server(app, 0)
            thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
            def api(path, payload=None, token=True):
                conn = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=10)
                headers = {'X-Countercurrent-Token': app.token} if token else {}
                if payload is not None: headers['Content-Type'] = 'application/json'
                conn.request('POST' if payload is not None else 'GET', path,
                             body=json.dumps(payload) if payload is not None else None, headers=headers)
                response = conn.getresponse(); data = json.loads(response.read()); conn.close()
                return response.status, data
            try:
                self.assertEqual(api('/api/jobs', token=False)[0], 403)
                self.assertEqual(api('/api/jobs')[1]['jobs'][0]['job_id'], jid)
                code, resumed = api('/api/job-resume', {'job_id': jid})
                self.assertEqual(code, 200); wait_job(app, resumed['job_id'])
                self.assertEqual(api('/api/job-delete', {'job_id': jid})[1]['status'], 'deleted_from_local_history')
                self.assertEqual(api('/api/jobs/' + jid)[0], 400)
            finally:
                server.shutdown(); server.server_close(); thread.join(timeout=5); app.close()


if __name__ == '__main__':
    unittest.main()

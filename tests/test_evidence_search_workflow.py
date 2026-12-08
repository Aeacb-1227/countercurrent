"""Real engine, saved CLI and authenticated HTTP evidence-preparation checks."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from urllib.request import Request, urlopen

from countercurrent.app import Application, make_server
from countercurrent.catalog import Catalog
from countercurrent.run_search import main, run_request
from countercurrent.scenario_ensemble import attach_ensemble

ROOT = Path(__file__).resolve().parents[1]


def evidence():
    return json.loads((ROOT / 'examples/opponent-evidence-hypothesis.json').read_text())


def team_request():
    r = json.loads((ROOT / 'examples/review.json').read_text())
    r.update(format_id='great-hypothesis', max_candidates=1, alternatives=[],
             own_policies=['protect_cheap'], opponent_policies=['protect_cheap'], seeds=[0])
    return r


class EvidenceSearchWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def test_python_and_saved_cli_agree_with_frozen_later_evaluation(self):
        request, facts = team_request(), evidence()
        expected = run_request(self.catalog, request, opponent_evidence=facts)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); request_file = root / 'request.json'; evidence_file = root / 'evidence.json'
            request_file.write_text(json.dumps(request)); evidence_file.write_text(json.dumps(facts))
            output = root / 'run'; errors = StringIO()
            with redirect_stdout(StringIO()), redirect_stderr(errors):
                code = main(['--request', str(request_file), '--opponent-evidence', str(evidence_file),
                             '--output-dir', str(output), '--db', str(root / 'cache.sqlite3')])
            self.assertEqual(code, 0, errors.getvalue())
            report = json.loads((output / 'report.json').read_text())
            self.assertEqual(report['results'], expected['results'])
            self.assertEqual(report['request'], expected['request'])
            self.assertEqual(report['opponent_evidence'], expected['opponent_evidence'])
            self.assertEqual(json.loads((output / 'input-request.json').read_text()), request)
            self.assertEqual(json.loads((output / 'opponent-evidence-input.json').read_text()), facts)
            held = json.loads((output / 'holdout.json').read_text())
            self.assertFalse(held['policy_reselected_on_holdout'])
            self.assertTrue(held['declared_evidence_split']['dates_strictly_later'])
            self.assertEqual(json.loads((output / 'manifest.json').read_text())['state'], 'complete')
            self.assertIn('hypothetical_fixture', (output / 'summary.md').read_text())
            self.assertIn('Unknown moves and IVs remain assumptions', (output / 'summary.md').read_text())
            for name in ('opponent-ensemble.json', 'opponent-evidence-input.json', 'holdout.json'):
                self.assertEqual((output / name).stat().st_mode & 0o777, 0o600)

    def test_anchor_mode_inherits_evidence_format_and_converts_guided_to_explicit_optimizer(self):
        # Anchor species leave their loadouts and order free. Small move pools
        # keep this CLI integration test focused on format and request conversion.
        anchors = ["caterpie", "weedle", "magikarp"]
        facts = evidence()
        facts["format_id"] = "great-evidence-fixture"
        for observation in facts["observations"]:
            observation["format_id"] = facts["format_id"]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); evidence_file = root / 'evidence.json'
            evidence_file.write_text(json.dumps(facts)); errors = StringIO()
            arguments = [argument for anchor in anchors for argument in ("--anchor", anchor)]
            with redirect_stdout(StringIO()), redirect_stderr(errors):
                code = main([*arguments,
                    '--opponent-evidence', str(evidence_file), '--output-dir', str(root / 'run'),
                    '--db', str(root / 'cache.sqlite3')])
            self.assertEqual(code, 0, errors.getvalue())
            saved = json.loads((root / 'run/request.json').read_text())
            self.assertEqual(saved['kind'], 'optimize')
            experiment = saved['request']['experiment']
            self.assertEqual(experiment['format_id'], facts['format_id'])
            self.assertNotIn('scenario_count', saved['request'])
            self.assertEqual([anchor['species_id'] for anchor in experiment['anchors']], anchors)
            report = json.loads((root / 'run/report.json').read_text())
            self.assertTrue(report['results'])

    def test_http_preparation_matches_python_and_effective_request_uses_shared_engine(self):
        facts = evidence()
        with tempfile.TemporaryDirectory() as directory:
            app = Application(directory, catalog=self.catalog)
            server = make_server(app, port=0)
            thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
            try:
                req = Request(f'http://127.0.0.1:{server.server_port}/api/opponent-ensemble',
                    data=json.dumps(facts).encode(), headers={'Content-Type': 'application/json',
                                                             'X-Countercurrent-Token': app.token})
                with urlopen(req, timeout=10) as response:
                    prepared = json.load(response)
                effective, ensemble, _ = attach_ensemble(self.catalog, team_request(), facts)
                self.assertEqual(prepared, ensemble)
                expected = run_request(self.catalog, team_request(), opponent_evidence=facts)
                self.assertEqual(run_request(self.catalog, effective)['results'], expected['results'])
                submit = Request(f'http://127.0.0.1:{server.server_port}/api/team-builder',
                    data=json.dumps({'schema_version': 1, 'kind': 'experiment', 'request': effective}).encode(),
                    headers={'Content-Type': 'application/json', 'X-Countercurrent-Token': app.token})
                with urlopen(submit, timeout=10) as response:
                    job_id = json.load(response)['job_id']
                deadline = time.monotonic() + 10
                while time.monotonic() < deadline:
                    poll = Request(f'http://127.0.0.1:{server.server_port}/api/jobs/{job_id}',
                                   headers={'X-Countercurrent-Token': app.token})
                    with urlopen(poll, timeout=10) as response:
                        job = json.load(response)
                    if job['status'] not in ('queued', 'running'):
                        break
                    time.sleep(.01)
                self.assertEqual(job['status'], 'complete', job.get('error'))
                self.assertEqual(job['result']['results'], expected['results'])
            finally:
                server.shutdown(); server.server_close(); thread.join(timeout=5); app.close()

    def test_rejected_evidence_does_not_launch_search_or_write_output(self):
        facts = evidence(); facts['format_id'] = 'wrong'
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); source = root / 'request.json'; other = root / 'evidence.json'
            source.write_text(json.dumps(team_request())); other.write_text(json.dumps(facts))
            with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                code = main(['--request', str(source), '--opponent-evidence', str(other),
                             '--output-dir', str(root / 'run'), '--db', str(root / 'cache.sqlite3')])
            self.assertEqual(code, 1)
            self.assertFalse((root / 'run').exists())
            self.assertFalse((root / 'cache.sqlite3').exists())


if __name__ == '__main__':
    unittest.main()

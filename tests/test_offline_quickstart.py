"""Exercise the README commands in fresh, network-blocked processes."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from time import perf_counter
import unittest

ROOT = Path(__file__).resolve().parents[1]
FORMATS = ('great', 'great-mega', 'ultra', 'ultra-mega', 'master', 'master-mega', 'holiday')
LOG = 'data/battle_logs/2026-11-06-received.txt'
GUARD = '''
import runpy
import sys

def offline(event, args):
    if event.startswith("socket."):
        raise SystemExit(f"Network attempt: {event}")
    if event == "subprocess.Popen":
        executable, command, _, _ = args
        # The collection path check uses only these local Git operations.
        if executable == "git" and command[1:2] == ["-C"] and (
            command[3:] == ["rev-parse", "--show-toplevel"]
            or (len(command) == 7 and command[3:6] == ["check-ignore", "-q", "--"])
        ):
            return
        raise SystemExit(f"Unexpected subprocess: {executable}")
    if event in {"os.system", "os.exec", "os.posix_spawn", "os.fork"}:
        raise SystemExit(f"Unexpected process launch: {event}")

sys.addaudithook(offline)
sys.argv = sys.argv[1:]
runpy.run_module(sys.argv[0], run_name="__main__", alter_sys=True)
'''


class OfflineQuickstartTest(unittest.TestCase):
    def run_cli(self, *args):
        command = [sys.executable, '-c', GUARD, 'countercurrent.' + args[0], *args[1:]]
        trace = Path(self.tmp.name) / 'network.trace'
        if os.environ.get('COUNTERCURRENT_TRACE_NETWORK') == '1':
            command = ['strace', '-qq', '-f', '-e', 'trace=network', '-e', 'signal=none', '-o', str(trace), *command]
        start = perf_counter()
        result = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, timeout=15)
        seconds = perf_counter() - start
        self.assertEqual(result.returncode, 0, f'{args}: {result.stderr}')
        self.assertEqual(result.stderr, '', args)
        if trace.exists():
            self.assertEqual(trace.read_text(), '', args)
        if os.environ.get('COUNTERCURRENT_BENCHMARK_OFFLINE') == '1':
            print(f'\n{args[0]} {" ".join(args[1:3])}: {seconds:.3f}s', flush=True)
            self.assertLess(seconds, 1, args)
        return result.stdout

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.scratch = Path(self.tmp.name)

    def test_saved_queries_status_and_search_strings(self):
        status = json.loads(self.run_cli('box', 'status', '--json'))
        indexed = {(row['name'], row['mode']): row for row in status}
        self.assertEqual(len(indexed), len(status))
        for fmt in FORMATS:
            for mode in ('box', 'meta'):
                with self.subTest(format=fmt, mode=mode):
                    saved = indexed[fmt, mode]
                    self.assertEqual(saved['status'], 'saved')
                    result = json.loads(self.run_cli('box', 'query', fmt, '--mode', mode))
                    self.assertTrue(result['complete'])
                    self.assertEqual(result['saved_orders'], saved['orders'])
                    best, = result['results']
                    self.assertEqual([build['species_id'] for build in best['team']], saved['team'])
                    self.assertEqual(best['score'], saved['score'])

        expected = '158,159,160,629,630,661,662,663,808,809,909,910,911'
        search = self.run_cli('search_strings', '--report', 'examples/box/baselines/ultra.json',
                              '--mode', 'hunt')
        self.assertEqual(search.strip(), expected)
        holiday = self.run_cli('search_strings', '--report', 'examples/box/baselines/holiday.json',
                               '--mode', 'keepers', '--top', '1')
        self.assertRegex(holiday.strip(), r'^[0-9,]+&cp-1500$')

    def test_log_and_trade_outputs_feed_digest(self):
        meta = self.scratch / 'observed.json'
        battles = self.scratch / 'battles.json'
        battles.write_text(self.run_cli('battle_log', LOG, '--format', 'great-mega',
                                        '--meta-out', str(meta)))
        report = json.loads(battles.read_text())
        self.assertEqual((report['wins'], report['losses'], report['ties']), (6, 4, 0))
        panel = json.loads(meta.read_text())
        self.assertEqual(panel['format'], 'great-mega')
        self.assertEqual(sum(row['weight'] for row in panel['teams']), 9)
        self.assertTrue(all(len(row['team']) == 3 for row in panel['teams']))

        scans = self.scratch / 'sample.csv'
        scans.write_text('Index,Name,Pokemon,CP,HP,Atk IV,Def IV,Sta IV,Level Min,Level Max\n'
                         '1,Azumarill,184,1490,195,0,15,15,45,45\n')
        trades = self.scratch / 'trades'
        self.run_cli('trade_list', '--input', str(scans), '--sample', '--output-dir', str(trades))
        trade_json = trades / 'trade-list.json'
        plan = json.loads(trade_json.read_text())
        self.assertTrue(plan['sample'])
        self.assertEqual(plan['scan_count'], 1)
        self.assertFalse(plan['review_scans'])
        self.assertTrue(any(row['copies'] for row in plan['priorities']
                            if row['species_id'] == 'azumarill'))
        self.assertIn('These scans are fictional', (trades / 'trade-list.md').read_text())

        # Keep the published digest snapshot tied to its original input set.
        # The default digest is free to discover newly bundled Cup baselines.
        snapshot_formats = (*FORMATS, 'little', 'love', 'fantasy')
        flags = [arg for fmt in snapshot_formats
                 for arg in ('--baseline', f'examples/box/baselines/{fmt}.json')]
        snapshot = self.run_cli('report_summary', *flags)
        self.assertEqual(snapshot, (ROOT / 'examples/report-summary/digest.md').read_text())
        digest_path = self.scratch / 'digest.md'
        self.run_cli('report_summary', '--battle-summary', str(battles),
                     '--trade-list', str(trade_json), '--output', str(digest_path))
        digest = digest_path.read_text()
        for label in ('GL', 'UL', 'ML', 'Holiday Cup (GL)'):
            self.assertIn(f'| {label} |', digest)
        self.assertIn('## Observed opponents', digest)
        self.assertIn("| altaria |", digest)
        self.assertIn('## Hunt and trade priorities', digest)

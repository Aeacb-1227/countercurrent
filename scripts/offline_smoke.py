"""Reproduce bundled repository workflows with stdlib Python, no browser or account."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def main():
    checkout = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix='countercurrent-offline-smoke-') as directory:
        root = Path(directory)
        commands = [
            ['countercurrent.run_search', '--capabilities'],
            ['countercurrent.workspace_state', '--data-dir', str(root / 'workspace'), '--kind', 'roster',
             '--import-file', 'examples/fictional-ready-roster.json', '--output', str(root / 'roster-export.json')],
            ['countercurrent.workspace_state', '--data-dir', str(root / 'restored-workspace'), '--kind', 'roster',
             '--import-file', str(root / 'roster-export.json'), '--output', str(root / 'roster-restored.json')],
            ['countercurrent.source_distinctiveness', '--species', 'ledian', '--fast', 'ROLLOUT',
             '--charged', 'ACROBATICS', '--charged', 'DYNAMIC_PUNCH'],
            ['countercurrent.scenario_ensemble', '--request', 'examples/opponent-evidence-hypothesis.json'],
            ['countercurrent.run_search', '--request', 'examples/review.json', '--holdout', 'examples/holdout.json',
             '--output-dir', str(root / 'saved'), '--db', str(root / 'cache.sqlite3')],
            ['countercurrent.run_search', '--request', 'examples/public-endgame-review.json',
             '--output-dir', str(root / 'public-endgame'), '--db', str(root / 'cache.sqlite3')],
            ['countercurrent.run_search', '--request', 'examples/joint-charge-review.json', '--holdout', 'examples/holdout.json',
             '--output-dir', str(root / 'joint'), '--db', str(root / 'cache.sqlite3')],
            ['countercurrent.execution_sensitivity', '--discovery', str(root / 'joint/report.json'),
             '--request', 'examples/execution-hypothesis.json', '--output-dir', str(root / 'joint-execution'),
             '--db', str(root / 'cache.sqlite3')],
            ['countercurrent.execution_sensitivity', '--discovery', str(root / 'saved/report.json'),
             '--request', 'examples/execution-hypothesis.json', '--output-dir', str(root / 'execution'),
             '--db', str(root / 'cache.sqlite3')],
            ['countercurrent.run_search', '--request', 'examples/survival-review.json',
             '--output-dir', str(root / 'survival'), '--db', str(root / 'cache.sqlite3')],
            ['countercurrent.charge_strategy', '--request', 'examples/charge-strategy-hypothesis.json',
             '--output-dir', str(root / 'charge-strategy'), '--db', str(root / 'cache.sqlite3')],
            ['countercurrent.ready_collection', '--request', 'examples/ready-collection-hypothesis.json',
             '--roster', 'examples/fictional-ready-roster.json', '--output-dir', str(root / 'ready'),
             '--db', str(root / 'cache.sqlite3'), '--holdout', 'examples/holdout.json'],
            ['countercurrent.loadout_atlas', '--db', str(root / 'atlas.sqlite3'), 'build',
             '--species', 'quagsire', '--species', 'melmetal', '--species', 'altaria', '--species', 'clodsire'],
            ['countercurrent.run_search', '--request', 'examples/atlas-team-search-hypothesis.json',
             '--loadout-atlas', str(root / 'atlas.sqlite3'), '--output-dir', str(root / 'atlas-search'),
             '--db', str(root / 'cache.sqlite3')],
        ]
        for args in commands:
            result = subprocess.run([sys.executable, '-m', *args], cwd=checkout,
                                    capture_output=True, text=True, timeout=600)
            if result.returncode:
                print('Failed ' + args[0] + ': ' + result.stderr, file=sys.stderr)
                return 1
            print('Passed ' + args[0])
        if json.loads((root / 'roster-export.json').read_text()) != json.loads((root / 'roster-restored.json').read_text()):
            raise ValueError('Workspace export/import changed roster facts')
        for name in ('saved', 'public-endgame', 'survival', 'execution', 'charge-strategy', 'ready', 'joint', 'joint-execution', 'atlas-search'):
            manifest = json.loads((root / name / 'manifest.json').read_text())
            if manifest['state'] != 'complete':
                raise ValueError(name + ' did not reach complete state')
        print('All offline workflows completed; temporary fictional outputs removed on exit.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

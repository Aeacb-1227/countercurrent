"""Ultra League screens and the read-only report inventory."""
import contextlib
import io
import json
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from countercurrent import box, box_query


class UltraTests(unittest.TestCase):
    def test_ultra_limits_and_saved_queries(self):
        catalog = box.Catalog.pinned(season=box.SEASON)
        cpms = box.load_reference_cpm()
        for fmt in ('ultra', 'ultra-mega'):
            mega = fmt.endswith('-mega')
            rules = box.ruleset_preflight(dict(format_id=fmt, ruleset_id=box.FORMATS[fmt]),
                                         catalog=catalog)
            self.assertEqual(rules['cp_cap'], 2500)
            self.assertEqual(rules['maximum_megas_per_team'], int(mega))
            for mode, folder in [('box', 'baselines'), ('meta', 'meta')]:
                report = box.read(box.EXAMPLES / folder / (fmt + '.json'))
                mega_ids = set()
                for item in report['box']:
                    build = box.parse_build(catalog, item)
                    species = catalog.species[build.species_id]
                    stats = box.modeled_stats(species, build, cpms, rules)
                    self.assertLessEqual(stats.cp, 2500)
                    if box.is_mega_form(species):
                        mega_ids.add(build.species_id)
                self.assertEqual(bool(mega_ids), mega)
                for row in box_query.saved_rows(report):
                    self.assertLessEqual(sum(b['species_id'] in mega_ids for b in row['team']), int(mega))
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    box.main(['query', fmt, '--mode', mode])
                self.assertEqual(json.loads(output.getvalue())['results'], report['baseline'][:1])

    def test_ordinary_ultra_rejects_mega_opponents(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stderr(io.StringIO()), \
                patch.object(box, 'battle_cell', side_effect=AssertionError), self.assertRaises(SystemExit):
            box.main(['ultra', '--meta', str(box.EXAMPLES / 'ultra-mega.json'),
                      '--cache', str(Path(tmp) / 'cache.sqlite3')])


class StatusTests(unittest.TestCase):
    def test_status_all_reports_without_engine(self):
        script = """
import runpy, sys
sys.argv = ['box', 'status', '--json']
try:
    runpy.run_module('countercurrent.box', run_name='__main__')
except SystemExit as exc:
    assert not exc.code
assert not {'countercurrent.catalog', 'countercurrent.experiments', 'sqlite3'} & sys.modules.keys()
"""
        rows = json.loads(subprocess.check_output([sys.executable, '-B', '-c', script], cwd=box.ROOT))
        names = [*box.FORMATS, *box_query.PRESETS]
        self.assertEqual({(r['name'], r['mode']) for r in rows},
                         {(f, mode) for f in names for mode in ('box', 'meta')})
        for row in rows:
            self.assertEqual(row['status'], 'saved')
            report = box.read(box.ROOT / row['path'])
            first = report['baseline'][0]
            self.assertEqual(row['team'], [b['species_id'] for b in first['team']])
            self.assertEqual(row['score'], first['score'])
            self.assertEqual(shlex.split(row['regenerate']),
                             ['python', '-m', 'countercurrent.box', row['name'],
                              '--mode', row['mode'], '--output', row['path']])

    def test_summary_tolerates_missing_and_damaged_files(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(box_query, 'EXAMPLES', Path(tmp)):
            folder = Path(tmp) / 'baselines'
            folder.mkdir()
            path = folder / 'ultra.json'
            path.write_text('{')
            result = {(r['name'], r['mode']): r for r in box_query.inventory()}
            self.assertEqual(result['ultra', 'box']['status'], 'invalid')
            self.assertEqual(result['ultra', 'meta']['status'], 'missing')
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                box.main(['summary'])
            self.assertIn('python -m countercurrent.box ultra --mode box', output.getvalue())
            self.assertEqual(path.read_text(), '{')

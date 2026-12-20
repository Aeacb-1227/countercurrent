import contextlib
from dataclasses import replace
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from countercurrent import box, box_query
from countercurrent.cup_config import eligible_species, load_cup


class SavedQueries(unittest.TestCase):
    def test_all_reports_cover_every_order(self):
        for name in (*box.FORMATS, 'holiday'):
            for folder in ('baselines', 'meta'):
                with self.subTest(name=name, folder=folder):
                    report = box.read(box.EXAMPLES / folder / (name + '.json'))
                    rows = box_query.saved_rows(report)
                    self.assertEqual(len(rows), report['baseline_orders'])
                    self.assertEqual(rows[:len(report['baseline'])], report['baseline'])
                    self.assertEqual(rows, sorted(rows, key=box.rank_key))
                    self.assertEqual(box_query.query(report)['results'], rows[:1])

    def test_filtered_order_beyond_shortlist_and_empty_result(self):
        report = box.read(box.EXAMPLES / 'baselines/great.json')
        rows = box_query.saved_rows(report)
        lead = next(b['species_id'] for b in report['box']
                    if b['species_id'] not in {r['team'][0]['species_id'] for r in rows[:2]})
        report['baseline'] = rows[:2]
        match = next(r for r in rows if r['team'][0]['species_id'] == lead)
        core = [b['species_id'] for b in match['team'][1:]]
        self.assertEqual(box_query.query(report, lead=lead, core=core)['results'], [match])
        self.assertEqual(box_query.query(report, core=['unknown'])['results'], [])
        del report['order_index']
        self.assertFalse(box_query.query(report)['complete'])

    def test_positions_and_recovery(self):
        report = box.read(box.EXAMPLES / 'baselines/great.json')
        rows = box_query.saved_rows(report)
        for name, slot in [('safe-swap', 1), ('closer', 2)]:
            result = box_query.query(report, ranking=name, top=10)['results']
            self.assertEqual(sum(r['orders'] for r in result), len(rows))
            self.assertEqual(result, sorted(result, key=lambda r: -r['mean_score']))
            for group in result:
                scores = [r['score'] for r in rows if r['team'][slot]['species_id'] == group['species_id']]
                self.assertAlmostEqual(group['mean_score'], sum(scores)/len(scores))
                self.assertEqual(group['best']['score'], max(scores))
        recovery = box_query.query(report, ranking='recovery', minimum=10, top=100)['results']
        self.assertTrue(recovery)
        self.assertTrue(all(r['lead_losses'] >= 10 for r in recovery))
        self.assertEqual(recovery, sorted(recovery, key=lambda r: -r['recovery_rate']))

    def test_cli_never_loads_battle_code_or_sqlite(self):
        script = """
import runpy, sys
sys.argv = ['box', 'query', 'holiday', '--mode', 'meta']
try:
    runpy.run_module('countercurrent.box', run_name='__main__')
except SystemExit as e:
    assert not e.code
assert not {'sqlite3', 'countercurrent.experiments', 'countercurrent.catalog'} & sys.modules.keys()
"""
        result = subprocess.check_output([sys.executable, '-B', '-c', script], cwd=box.ROOT)
        self.assertEqual(json.loads(result)['cup'], 'holiday')

    def test_custom_report_read_only_and_malformed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'private.json'
            path.write_bytes((box.EXAMPLES / 'baselines/master.json').read_bytes())
            before = path.stat().st_mtime_ns
            with patch.object(box, 'battle_cell', side_effect=AssertionError), \
                    patch.object(box, 'ExperimentCache', side_effect=AssertionError), \
                    contextlib.redirect_stdout(io.StringIO()):
                box.main(['query', '--report', str(path), '--lead', 'palkia_origin'])
            self.assertEqual(path.stat().st_mtime_ns, before)
            self.assertEqual(list(path.parent.iterdir()), [path])
            path.write_text('{}')
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                box.main(['query', '--report', str(path)])


class HolidayCup(unittest.TestCase):
    def test_eligibility_and_named_bans(self):
        catalog = box.Catalog.pinned(season=box.SEASON)
        cup = load_cup(box_query.PRESETS['holiday'])
        eligible = lambda spec: {p['speciesId'] for p in eligible_species(catalog, spec)[0]}
        ids = eligible(cup)
        self.assertTrue({'talonflame', 'cradily', 'morpeko_full_belly'} <= ids)
        self.assertFalse({'azumarill', 'clodsire', 'sableye_mega'} & ids)
        banned = replace(cup, rules=(*cup.rules, {'op': 'ban_species', 'names': ['Talonflame']}))
        self.assertNotIn('talonflame', eligible(banned))
        with self.assertRaises(ValueError):
            eligible(replace(cup, rules=({'op': 'allow_types', 'types': ['typo']},)))

    def test_preset_rejects_invalid_opposition_and_addition(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stderr(io.StringIO()):
            args = ['holiday', '--cache', str(Path(tmp) / 'cache.db')]
            for extra in (['--add', 'azumarill'], ['--meta', str(box.EXAMPLES / 'great.json')],
                          ['--cup', str(box_query.PRESETS['holiday'])]):
                with self.subTest(extra=extra), self.assertRaises(SystemExit):
                    box.main(args + extra)

import contextlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from countercurrent import box


class BoxTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.panel = self.root / 'sample.json'
        self.row = {'team': ['altaria', 'melmetal', 'cramorant'], 'weight': 2}
        self.panel.write_text(json.dumps([self.row, self.row]))
        self.roster = self.root / 'box.json'
        self.roster.write_text(json.dumps({'great': ['azumarill', 'clodsire', 'melmetal']}))

    def screen(self, *extra):
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(io.StringIO()):
            box.main(['great', '--cache', str(self.root / 'cache.sqlite3'),
                      '--box', str(self.roster), '--meta', str(self.panel), *map(str, extra)])
        return json.loads(output.getvalue())

    def test_real_battles_reweight_and_extend(self):
        first = self.screen()
        self.assertEqual((first['opponents'], first['weight'], first['baseline_orders']), (1, 4, 6))
        with patch.object(box, 'battle_cell', wraps=box.battle_cell) as battle:
            self.assertEqual(first, self.screen())
            self.panel.write_text(json.dumps([self.row]))
            changed = self.screen()
            self.assertNotEqual(changed['panel_key'], first['panel_key'])
            self.assertEqual(changed['weight'], 2)
            battle.assert_not_called()
            result = self.screen('--trade', 'talonflame')
            self.assertEqual(battle.call_count, 18)
            self.assertEqual(result['baseline'], changed['baseline'])
            self.assertIn(result['addition'], result['with_addition'][0]['team'])
            old = result['baseline'][0]['score']
            new = result['with_addition'][0]['score']
            self.assertEqual(result['expanded_best']['score'], max(old, new))
            self.assertEqual(result['delta_pp'], max(0, new-old)*100)
            self.assertEqual(result, self.screen('--add', 'talonflame'))
            self.assertEqual(battle.call_count, 18)

    def test_reject_bad_panels(self):
        for row in (dict(self.row, weight=0), dict(self.row, weight=True),
                    dict(team=['melmetal']*3), dict(team=['altaria', 'sableye_mega', 'melmetal'])):
            with self.subTest(row=row), self.assertRaises(SystemExit):
                self.panel.write_text(json.dumps([row]))
                self.screen()

    def test_cup_filters_own_and_validates_opponents(self):
        opts = ('--cup', box.ROOT / 'data/cups/2026-go-laic.json',
                '--box', box.EXAMPLES / 'laic-box.json')
        with self.assertRaises(SystemExit):
            self.screen(*opts)
        result = self.screen(*opts, '--meta', box.EXAMPLES / 'laic.json')
        self.assertEqual(result['excluded'], ['azumarill'])
        self.assertEqual(result['baseline_orders'], 24)

    def test_mega_plus_and_csv(self):
        kit = box.reference_kits('master')['mewtwo_mega_y']
        self.assertEqual(kit['mega_level'], 4)
        self.assertEqual(len(kit['charged_moves']), 2)
        path = self.root / 'sample.csv'
        path.write_text('species_ids,count\naltaria/melmetal/cramorant,2\n')
        self.assertEqual(box.load_sample(path), [self.row])

    def test_saved_screens(self):
        for fmt in box.FORMATS:
            data = box.read(box.EXAMPLES / 'baselines' / (fmt + '.json'))
            self.assertEqual(data['ruleset'], box.FORMATS[fmt])
            self.assertEqual(data['baseline_orders'], {'master-mega': 96, 'great-mega': 120}.get(fmt, 60))
            for row in data['baseline']:
                self.assertEqual(row['wins'] + row['losses'] + row['ties'], data['weight'])
                self.assertEqual(row['score'], (row['wins'] + row['ties']/2)/data['weight'])

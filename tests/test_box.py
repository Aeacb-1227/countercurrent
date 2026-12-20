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
            self.assertEqual(data['baseline_orders'], {'master-mega': 96, 'great-mega': 120, 'ultra-mega': 120}.get(fmt, 60))
            for row in data['baseline']:
                self.assertEqual(row['wins'] + row['losses'] + row['ties'], data['weight'])
                self.assertEqual(row['score'], (row['wins'] + row['ties']/2)/data['weight'])

    def test_opening_requires_unilateral_lead_faint(self):
        loss = 'a:forced_swap:1:turn=23'
        self.assertTrue(box.lost_opening(['b:charge:MOVE', loss, 'b:forced_swap:2:turn=41']))
        self.assertFalse(box.lost_opening([loss, 'b:forced_swap:2:turn=23']))
        for event in ('b:swap:1', 'a:post_charge_swap:2:turn=7', 'b:forced_swap:2:turn=7'):
            self.assertFalse(box.lost_opening([event, loss]))
        self.assertFalse(box.lost_opening([]))

    def test_recovery_breaks_ties_but_never_overrides_team_score(self):
        teams = [dict(score=.5, opening_recoveries=0, recovery_wins=0), dict(score=.5, opening_recoveries=0, recovery_wins=2),
                 dict(score=.6, opening_recoveries=0, recovery_wins=1)]
        self.assertEqual(sorted(teams, key=box.rank_key), [teams[2], teams[1], teams[0]])

    def test_mixed_panel_in_both_modes(self):
        self.panel.write_text((box.EXAMPLES / 'mixed.json').read_text())
        owned = self.screen()
        self.assertEqual(owned['synthetic_lines'], 3)
        self.assertEqual(owned['weight'], 20)
        self.assertEqual(owned['baseline_orders'], 6)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            box.main(['great', '--mode', 'meta', '--orders-per-lead', '0',
                      '--cache', str(self.root / 'cache.sqlite3'), '--meta', str(self.panel)])
        meta = json.loads(output.getvalue())
        self.assertEqual(meta['panel_key'], owned['panel_key'])
        self.assertEqual(meta['baseline_orders'], 24)
        self.assertEqual({b['species_id'] for b in meta['box']},
                         {'altaria', 'melmetal', 'clodsire', 'cramorant'})
        with self.assertRaises(SystemExit):
            self.screen('--mode', 'meta')

    def test_invalid_mixed_panel(self):
        for value in ({'usage': {'melmetal': 1}}, {'usage': {'altaria': -1}},
                      {'format': 'master', 'teams': [self.row]}, {'usage': []}):
            self.panel.write_text(json.dumps(value))
            with self.assertRaises(SystemExit):
                self.screen()

    def test_weighted_recovery_score(self):
        self.panel.write_text(json.dumps([self.row, dict(team=list(reversed(self.row['team'])))]))
        real = box.battle_cell

        def simulate(*args, **kwargs):
            cell = real(*args, **kwargs)
            cell['events'] = ['a:forced_swap:1:turn=25']
            return cell

        with patch.object(box, 'battle_cell', side_effect=simulate):
            report = self.screen()
        for result in report['baseline']:
            self.assertEqual(result['lead_losses'], 3)
            self.assertEqual(result['recovery_wins'], result['wins'])
            self.assertEqual(result['recovery_rate'], result['wins']/3)

    def test_lead_duel_requires_both_priority_branches(self):
        root = self.root
        for outcome, losses in [('LL', 4), ('LW', 0), ('DL', 0)]:
            with self.subTest(outcome=outcome), patch.object(box, 'duel', return_value=outcome), \
                    patch.object(box, 'lost_opening', return_value=False):
                self.root = root / outcome
                result = self.screen()
                for row in result['baseline']:
                    self.assertEqual(row['lead_losses'], losses)
                    self.assertEqual(row['recovery_wins'], row['wins'] if losses else 0)
                    self.assertEqual(row['recovery_rate'] is None, not losses)

    def test_saved_modes_share_panel_and_recovery_accounting(self):
        for fmt in box.FORMATS:
            owned, meta = (box.read(box.EXAMPLES / folder / (fmt + '.json'))
                           for folder in ('baselines', 'meta'))
            self.assertEqual(owned['panel_key'], meta['panel_key'])
            self.assertEqual((owned['mode'], meta['mode']), ('box', 'meta'))
            self.assertEqual(meta['baseline_orders'], 6 * len(meta['box']))
            for report in (owned, meta):
                self.assertEqual(report['baseline'], sorted(report['baseline'], key=box.rank_key))
                for row in report['baseline']:
                    self.assertLessEqual(row['opening_recoveries'], row['recovery_wins'])
                    self.assertLessEqual(row['recovery_wins'], min(row['wins'], row['lead_losses']))
                    expected = row['recovery_wins']/row['lead_losses'] if row['lead_losses'] else None
                    self.assertEqual(row['recovery_rate'], expected)

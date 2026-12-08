import csv
from copy import deepcopy
from datetime import date
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO

from countercurrent.catalog import Catalog
from countercurrent.experiments import parse_scenarios
from countercurrent.meta_opponent_log import MetaOpponentTeam, render_csv
from countercurrent.meta_weights import attach_meta_weights
from countercurrent.run_search import main

ROOT = Path(__file__).resolve().parents[1]
PUBLIC_FIELDS = ('source', 'league', 'cup', 'rating_floor', 'battles',
                 'window_start', 'window_end', 'section', 'pokemon', 'value', 'value_kind')

def build(sid, fast, *charges):
    return {'species_id': sid, 'fast_move': fast, 'charged_moves': list(charges)}

A = [
    build('melmetal', 'THUNDER_SHOCK', 'DOUBLE_IRON_BASH', 'DYNAMIC_PUNCH'),
    build('altaria', 'DRAGON_BREATH', 'MOONBLAST', 'FLAMETHROWER'),
    build('mimikyu', 'SHADOW_CLAW', 'PLAY_ROUGH', 'SHADOW_SNEAK'),
]
B = [
    build('azumarill', 'BUBBLE', 'ICE_BEAM', 'PLAY_ROUGH'),
    build('clodsire', 'POISON_STING', 'EARTHQUAKE', 'STONE_EDGE'),
    build('stunfisk', 'THUNDER_SHOCK', 'DISCHARGE', 'MUD_BOMB'),
]
C = [
    build('thievul', 'SUCKER_PUNCH', 'ICY_WIND', 'NIGHT_SLASH'),
    build('cramorant', 'PECK', 'SURF', 'FLY'),
    build('corviknight', 'SAND_ATTACK', 'IRON_HEAD', 'AIR_CUTTER'),
]

class MetaWeightsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)
        self.config = {'schema_version': 1, 'format_id': 'great-mega',
            'as_of': '2026-11-06', 'owner_from': '2026-11-03',
            'owner_csvs': ['owner.csv'],
            'public_slices': [
                {'source': 'GO Battle Log', 'rating_floor': '2000', 'csv': 'public.csv',
                 'window_start': '2026-10-12', 'window_end': '2026-11-06'},
                {'source': 'BattleFlow', 'rating_floor': 'all', 'csv': 'public.csv',
                 'window_start': '2026-11-03', 'window_end': '2026-11-10',
                 'captured_on': '2026-11-06'},
            ]}
        self.request = {'format_id': 'great-mega', 'ruleset_id': 'mega_great_1500_v1',
            'mode': 'review', 'team': A, 'own_policies': ['typed_pressure_protect'],
            'opponent_policies': ['typed_pressure_protect'], 'seeds': [1],
            'scenarios': [{'id': name, 'team': team, 'basis': 'hypothesis', 'weight': w}
                          for name, team, w in [('a', A, 1), ('a-other', [A[0], A[2], A[1]], 3),
                                                ('b', B, 2), ('c', C, 2)]]}
        self.owner = [
            self.observation('1', ('Melmetal','Mimikyu','Altaria')),
            self.observation('2', ('Melmetal','Altaria','Mimikyu')),
            self.observation('3', ('Azumarill','Clodsire','Stunfisk')),
            self.observation('other-format', ('Azumarill','Clodsire','Stunfisk'), fmt='great'),
            self.observation('unknown-day', ('Melmetal','Altaria','Mimikyu'), day=None),
            self.observation('outside', ('Azumarill','Clodsire','Stunfisk'), day=date(2026, 10, 20)),
        ]
        self.public = [
            ('GO Battle Log','great','Mega','2000',311,'2026-10-12','2026-11-06','meta','melmetal',60,'count'),
            ('GO Battle Log','great','Mega','2000',311,'2026-10-12','2026-11-06','meta','stunfisk',10,'count'),
            ('GO Battle Log','great','Mega','0',424,'2026-10-12','2026-11-06','meta','stunfisk',200,'count'),
            ('GO Battle Log','great','Mega','2000',311,'2026-10-12','2026-11-06','lead','stunfisk',200,'count'),
            ('GO Battle Log','ultra','Mega','2000',311,'2026-10-12','2026-11-06','meta','stunfisk',200,'count'),
            ('BattleFlow','great','Mega','all',316,'2026-11-03','2026-11-10','most_used','Clodsire',8,'pct'),
            ('BattleFlow','great','Mega','all',316,'2026-11-03','2026-11-10','most_used','Altaria',8,'pct'),
        ]
        self.write_inputs()

    @staticmethod
    def observation(n, team, *, fmt='great-mega', day=date(2026, 11, 5)):
        return MetaOpponentTeam('owner', n, date(2026, 11, 6), day, fmt, 'great', 'self_report', team)

    def write_inputs(self):
        (self.dir/'owner.csv').write_text(render_csv(self.owner))
        with (self.dir/'public.csv').open('w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(PUBLIC_FIELDS)
            writer.writerows(self.public)

    def apply(self, request=None):
        return attach_meta_weights(self.catalog, self.request if request is None else request,
                                   self.config, base_dir=self.dir)

    def test_weights_reach_the_normal_scenario_parser(self):
        request = deepcopy(self.request)
        effective, audit = self.apply()
        self.assertEqual(self.request, request)
        values = {sid: w for sid, _, w, _ in parse_scenarios(self.catalog, effective['scenarios'])}
        self.assertAlmostEqual(sum(values.values()), 1)
        self.assertAlmostEqual(values['a-other'], values['a'] * 3)
        a_public = (60/70 + .5) / 2
        self.assertAlmostEqual(values['a']+values['a-other'], .15 * .5 + .60 * a_public + .25 * 2/3)
        self.assertAlmostEqual(values['c'], .15 * .25)
        self.assertEqual(audit['distinct_lineups'], 3)
        self.assertEqual(audit['owner']['complete_battles'], 3)
        self.assertEqual(audit['owner']['matched_complete_battles'], 3)
        self.assertEqual([x['battles_as_reported'] for x in audit['public']], [311,316])
        self.assertFalse(audit['population_representative'])

    def test_owner_fallback_uses_appearance_and_deduplicates_across_files(self):
        self.owner.append(self.observation('absent-line', ('Azumarill','Clodsire','Altaria')))
        self.write_inputs()
        (self.dir/'repeat.csv').write_text(render_csv(self.owner[:2]))
        self.config['owner_csvs'].append('repeat.csv')
        self.config['include_receipt_dated_owner'] = True
        _, audit = self.apply()
        self.assertEqual(audit['owner']['complete_battles'], 5)
        self.assertEqual(audit['owner']['matched_complete_battles'], 4)
        self.assertEqual(audit['owner']['receipt_dated_battles'], 1)
        self.assertAlmostEqual(sum(w['effective'] for w in audit['scenario_weights'].values()), 1)

    def test_explicit_aliases_and_unresolved_labels(self):
        self.owner.append(self.observation('alias', ('Altaria', 'Magic Teddy', 'Thievul')))
        self.write_inputs()
        _, audit = self.apply()
        self.assertEqual(audit['owner']['unresolved_labels'], {'Magic Teddy':1})
        self.config['form_aliases'] = {'magic teddy':'mimikyu'}
        _, audit = self.apply()
        self.assertEqual(audit['owner']['unresolved_labels'], {})
        self.assertEqual(audit['owner']['complete_battles'], 4)

    def test_wrong_format_duplicates_and_invalid_values_fail(self):
        with self.assertRaisesRegex(ValueError, 'matching Mega'):
            self.apply({**self.request, 'format_id': 'great-mega-other'})
        self.public.append(self.public[0])
        self.write_inputs()
        with self.assertRaisesRegex(ValueError, 'Duplicate Pokémon'):
            self.apply()
        self.public[-1] = (*self.public[0][:8], 'altaria', float('nan'), 'count')
        self.write_inputs()
        with self.assertRaisesRegex(ValueError, 'Invalid public usage'):
            self.apply()

    def test_public_snapshots_must_have_been_available_as_of(self):
        _, audit = self.apply()
        self.assertFalse(audit['public'][0]['in_progress_at_capture'])
        self.assertTrue(audit['public'][1]['in_progress_at_capture'])
        self.assertEqual(audit['public'][1]['captured_on'], '2026-11-06')

        partial = self.config['public_slices'][1]
        del partial['captured_on']
        with self.assertRaisesRegex(ValueError, 'by as_of'):
            self.apply()
        partial['captured_on'] = '2026-11-07'
        with self.assertRaisesRegex(ValueError, 'by as_of'):
            self.apply()

    def test_requires_explicit_battery_and_usable_owner_data(self):
        with self.assertRaisesRegex(ValueError, 'explicit opponent'):
            self.apply({k:v for k,v in self.request.items() if k != 'scenarios'})
        self.config['owner_from'] = '2026-11-06'
        with self.assertRaisesRegex(ValueError, 'No scoped complete owner'):
            self.apply()

    def test_real_repo_sample_resolves_and_cli_persists_weights(self):
        cfg = ROOT/'examples/mega-great-meta-weights.json'
        req = self.dir/'request.json'
        req.write_text(json.dumps(self.request))
        output = self.dir/'run'
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            status = main(['--request', str(req), '--meta-weights', str(cfg),
                           '--output-dir', str(output), '--db', str(self.dir/'cache.sqlite3')])
        self.assertEqual(status, 0)
        audit = json.loads((output/'meta-weights.json').read_text())
        report = json.loads((output/'report.json').read_text())
        self.assertEqual(audit, report['meta_weights'])
        self.assertTrue((output/'input-request.json').is_file())
        self.assertEqual(audit['owner']['receipt_dated_battles'], 15)
        self.assertAlmostEqual(sum(row['effective'] for row in audit['scenario_weights'].values()), 1)

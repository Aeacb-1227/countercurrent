from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from countercurrent.app import Application
from countercurrent.catalog import Catalog, battle_stats, load_reference_cpm
from countercurrent.ready_collection import ready_specimen_pool, search_ready_collection, main
from countercurrent.run_search import run_request
from countercurrent.validation import freeze_discovery

ROOT = Path(__file__).resolve().parents[1]


def roster():
    return json.loads((ROOT / 'examples/fictional-ready-roster.json').read_text())


def request():
    raw = json.loads((ROOT / 'examples/ready-collection-hypothesis.json').read_text())
    raw['experiment'].update(own_policies=['protect_cheap'], opponent_policies=['protect_cheap'])
    return raw


class ReadyCollectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()
        cls.result = search_ready_collection(cls.catalog, request(), roster())

    def test_ready_search_exhausts_actual_profiles_without_source_move_expansion(self):
        r = self.result
        self.assertEqual(len(r['results']), 24)
        self.assertTrue(r['coverage']['exhaustive_in_declared_modelable_pool'])
        self.assertEqual(r['coverage']['candidate_pool_basis'], 'declared_exact_stat_and_equipment_profiles')
        self.assertEqual(r['collection_scope']['eligible_specimens'], 4)
        self.assertFalse(r['collection_scope']['global_discovery_modified'])
        self.assertFalse(r['collection_scope']['stat_and_equipment_powerups_or_changes_applied'])
        actual = {s['species_id']: s for s in roster()['specimens'][:4]}
        for row in r['results']:
            for member, ids, cp in zip(row['team'], row['supplied_ready_specimens_by_slot'], row['modeled_cp_by_slot']):
                s = actual[member['species_id']]
                self.assertEqual(member['fast_move'], s['fast_move'])
                self.assertEqual(set(member['charged_moves']), set(s['charged_moves']))
                self.assertEqual((member['ivs'], member['level'], cp), (s['ivs'], s['level'], s['cp']))
                self.assertEqual(ids, [s['specimen_id']])
        self.assertFalse(r['eligible_for_strategic_ranking'])
        self.assertEqual(r['collection_scope']['specimen_checks'][-1]['status'], 'missing_confirmed_inputs')

    def test_effective_request_replays_through_shared_python_and_api_dispatch(self):
        effective = self.result['request']
        again = run_request(self.catalog, effective)
        self.assertEqual(again['run_id'], self.result['run_id'])
        expected = deepcopy(self.result['results'])
        for row in expected:
            row.pop('supplied_ready_specimens_by_slot'); row.pop('modeled_cp_by_slot')
        self.assertEqual(again['results'], expected)
        with tempfile.TemporaryDirectory() as directory:
            app = Application(directory, catalog=self.catalog)
            try:
                job = app.call('/api/team-builder', {'schema_version': 1, 'kind': 'experiment', 'request': effective})
                self.assertEqual(job['status'], 'queued')
                # This checks dispatch and replay, so wait for this job's worker
                # to finish persisting the result before reading the API state.
                app.jobs[job['job_id']]['future'].result()
                state = app.job(job['job_id'])
                self.assertEqual(state['status'], 'complete', state['error'])
                self.assertEqual(state['result']['run_id'], self.result['run_id'])
                self.assertEqual(state['result']['results'], expected)
            finally:
                app.close()

    def test_current_level_is_uniquely_derived_without_changing_raw_roster(self):
        raw = roster(); original = deepcopy(raw)
        raw['specimens'][0].pop('level'); before = deepcopy(raw)
        _, _, checks = ready_specimen_pool(self.catalog, raw)
        first = checks[0]
        self.assertEqual(first['effective_level'], original['specimens'][0]['level'])
        self.assertIn('uniquely_derived', first['level_basis'])
        self.assertEqual(raw, before)

    def test_unknown_conflicting_and_ambiguous_stats_are_diagnostics_not_defaults(self):
        raw = roster()
        raw['specimens'][0]['cp'] += 1
        raw['specimens'][1]['ivs'] = None
        raw['specimens'][2]['cp'] = 1501
        raw['specimens'][3]['level'] = 51.5
        _, _, checks = ready_specimen_pool(self.catalog, raw)
        self.assertEqual([r['status'] for r in checks[:4]], ['cp_ivs_level_source_conflict', 'missing_confirmed_inputs', 'outside_1500_cp_cap', 'unsupported_effective_level'])
        low = {'specimen_id': 'fictional-low', 'species_id': 'shedinja', 'fast_move': 'SHADOW_CLAW',
               'charged_moves': ['SHADOW_SNEAK'], 'move_evidence': 'user_confirmed', 'build_ready': True,
               'ivs': [0, 0, 0], 'cp': 10}
        _, _, checks = ready_specimen_pool(self.catalog, {'flags': [], 'specimens': [low]})
        self.assertEqual(checks[0]['status'], 'ambiguous_effective_level')
        self.assertGreater(len(checks[0]['possible_levels']), 1)

    def test_exact_anchor_and_user_pool_cannot_escape_confirmed_equipment(self):
        raw = request(); own = roster()['specimens'][0]
        raw['experiment']['anchors'] = [{k: own[k] for k in ('species_id', 'fast_move', 'charged_moves', 'ivs', 'level')}]
        raw['experiment']['anchors'][0]['slot'] = 0
        r = search_ready_collection(self.catalog, raw, roster())
        self.assertTrue(all(row['team'][0]['species_id'] == own['species_id'] for row in r['results']))
        raw['experiment']['anchors'][0]['fast_move'] = 'WATER_GUN'
        with self.assertRaisesRegex(ValueError, 'no matching supplied ready'):
            search_ready_collection(self.catalog, raw, roster())
        raw = request(); raw['experiment']['candidate_species'] = ['quagsire', 'melmetal', 'altaria']
        r = search_ready_collection(self.catalog, raw, roster())
        self.assertEqual(len(r['results']), 6)
        self.assertTrue(all(all(b['species_id'] != 'ledian' for b in row['team']) for row in r['results']))

    def test_identical_profiles_keep_all_specimen_ids_and_changed_stats_change_run_identity(self):
        raw = roster(); copy = deepcopy(raw['specimens'][0]); copy['specimen_id'] = 'fictional-second-copy'; raw['specimens'].append(copy)
        r = search_ready_collection(self.catalog, request(), raw)
        self.assertEqual(r['collection_scope']['eligible_specimens'], 5)
        self.assertEqual(r['collection_scope']['distinct_stat_equipment_profiles'], 4)
        for row in r['results']:
            for build, ids in zip(row['team'], row['supplied_ready_specimens_by_slot']):
                if build['species_id'] == 'quagsire':
                    self.assertEqual(set(ids), {'fictional-ready-1', 'fictional-second-copy'})
        raw = roster(); s = raw['specimens'][0]; s['level'] -= .5
        s['cp'] = battle_stats(self.catalog.species[s['species_id']], tuple(s['ivs']), s['level'], load_reference_cpm()).cp
        changed = search_ready_collection(self.catalog, request(), raw)
        self.assertNotEqual(changed['run_id'], self.result['run_id'])

    def test_frozen_evaluation_receives_the_actual_current_builds(self):
        frozen = freeze_discovery(self.catalog, self.result)
        self.assertEqual([row['team'] for row in frozen['teams']], [row['team'] for row in self.result['results']])
        self.assertTrue(all('level' in member and 'ivs' in member for row in frozen['teams'] for member in row['team']))

    def test_budget_and_missing_ready_inputs_fail_without_scored_cells(self):
        raw = request(); raw['experiment']['max_battles'] = 1
        with patch('countercurrent.experiments.battle_cell') as run:
            with self.assertRaisesRegex(ValueError, 'requires.*cells'):
                search_ready_collection(self.catalog, raw, roster())
            run.assert_not_called()
        empty = {'flags': [{'species_id': 'quagsire', 'ownership_state': 'owned_confirmed'}], 'specimens': []}
        with self.assertRaisesRegex(ValueError, 'No fully supplied'):
            search_ready_collection(self.catalog, request(), empty)
        with self.assertRaises(InterruptedError):
            search_ready_collection(self.catalog, request(), roster(), cancelled=lambda: True)

    def test_saved_cli_keeps_exact_private_inputs_and_complete_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); req = root / 'input.json'; roster_path = root / 'roster.json'
            req.write_text(json.dumps(request())); roster_path.write_text(json.dumps(roster()))
            args = ['--request', str(req), '--roster', str(roster_path), '--output-dir', str(root / 'out'), '--db', str(root / 'cache.sqlite3')]
            errors = StringIO()
            with redirect_stdout(StringIO()), redirect_stderr(errors):
                self.assertEqual(main(args), 0, errors.getvalue())
                self.assertEqual(main(args), 1)
            output = root / 'out'
            self.assertEqual(json.loads((output / 'roster.json').read_text()), roster())
            self.assertEqual(json.loads((output / 'request.json').read_text()), request())
            saved = json.loads((output / 'report.json').read_text())
            self.assertEqual(saved['cache'], {'hits': 0, 'misses': saved['battery_cells']})
            expected = deepcopy(self.result); expected['cache'] = saved['cache']
            self.assertEqual(saved, expected)
            self.assertIn('effective level', (output / 'summary.md').read_text())
            self.assertEqual(json.loads((output / 'manifest.json').read_text())['state'], 'complete')

    def test_saved_cli_holdout_keeps_team_stats_order_and_policy_frozen(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); req = root / 'input.json'; roster_path = root / 'roster.json'
            req.write_text(json.dumps(request())); roster_path.write_text(json.dumps(roster()))
            with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                code = main(['--request', str(req), '--roster', str(roster_path), '--output-dir', str(root / 'out'),
                             '--db', str(root / 'cache.sqlite3'), '--holdout', str(ROOT / 'examples/holdout.json')])
            self.assertEqual(code, 0)
            output = root / 'out'
            report = json.loads((output / 'report.json').read_text())
            held = json.loads((output / 'holdout.json').read_text())
            self.assertFalse(held['policy_reselected_on_holdout'])
            self.assertEqual([(r['team'], r['best_tested_policy']) for r in held['results_in_frozen_discovery_order_not_test_ranked']],
                             [(r['team'], r['best_tested_policy']) for r in report['results']])
            self.assertEqual(json.loads((output / 'manifest.json').read_text())['holdout_file'], 'holdout.json')

    def test_ready_mega_preserves_the_specimen_and_reports_downscaled_battle_cp(self):
        cpms = load_reference_cpm()
        sid = "charizard_mega_y"
        native_cp = battle_stats(self.catalog.species[sid], (15, 15, 15), 50, cpms).cp
        self.assertGreater(native_cp, 1500)
        data = roster()
        data["specimens"] = data["specimens"][:2] + [
            {"specimen_id": "test-mega", "species_id": sid, "fast_move": "AIR_SLASH",
             "charged_moves": ["AIR_CUTTER", "BLAST_BURN"], "ivs": [15, 15, 15],
             "cp": native_cp, "level": 50, "build_ready": True, "move_evidence": "user_confirmed"}]
        settings = request()
        settings["experiment"].update(format_id="great-mega-hypothesis", ruleset_id="mega_great_1500_v1")
        result = search_ready_collection(self.catalog, settings, data)
        self.assertTrue(result["results"])
        for row in result["results"]:
            member, cp = next((member, cp) for member, cp in zip(row["team"], row["modeled_cp_by_slot"])
                              if member["species_id"] == sid)
            self.assertEqual(member["level"], 50)
            self.assertLessEqual(cp, 1500)
        check = result["collection_scope"]["specimen_checks"][-1]
        self.assertEqual(check["status"], "eligible_supplied_ready_profile")
        self.assertEqual(check["supplied_cp"], native_cp)

"""Source-wide knowledge, saved comparisons, commitments and frozen replay."""
from copy import deepcopy
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest

from countercurrent.catalog import Catalog
from countercurrent.engine_contract import capabilities
from countercurrent.experiment_cache import ExperimentCache
from countercurrent.execution_sensitivity import evaluate_execution
from countercurrent.public_knowledge import public_move_options
from countercurrent.run_search import main, run_request
from countercurrent.validation import evaluate_frozen

ROOT = Path(__file__).resolve().parents[1]


class PublicEndgameWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def request(self):
        raw = json.loads((ROOT / 'examples/review.json').read_text())
        raw.update(alternatives=[], max_candidates=1, seeds=[0],
                   own_policies=['shield_tree_endgame_overfarm'], opponent_policies=['shield_tree_endgame'])
        return raw

    def test_source_knowledge_keeps_every_declared_attack_and_mega_extra(self):
        for sid in ('quagsire', 'sableye_mega', 'morpeko_full_belly'):
            with self.subTest(sid=sid):
                source = self.catalog.species[sid]
                options = public_move_options(self.catalog, sid)
                self.assertIsNotNone(options)
                declared = {mid for field in ('chargedMoves', 'extraChargedMoves')
                            for mid in source.get(field, ()) if self.catalog.moves[mid].get('energy', 0) > 0}
                self.assertTrue(declared <= {mid for mid, _ in options.charged})
        self.assertIn('AURA_WHEEL_DARK', dict(public_move_options(self.catalog, 'morpeko_full_belly').charged))
        self.assertIsNone(public_move_options(self.catalog, 'missing-species'))

    def test_missing_source_fields_return_unknown_without_partial_filtering(self):
        copied = self.catalog.snapshot()
        copied.moves['MUD_SHOT'].pop('turns')
        self.assertIsNone(public_move_options(copied, 'quagsire'))
        self.assertTrue(capabilities(self.catalog)['optional_public_energy_endgame_policies'])

    def test_saved_cli_cache_and_baselines_keep_the_same_complete_cells(self):
        raw = self.request()
        raw['own_policies'] += ['shield_tree_catch_guard_overfarm', 'shield_tree_bank_overfarm']
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with ExperimentCache(root / 'cells.sqlite3') as cache:
                first = run_request(self.catalog, raw, cache=cache)
                second = run_request(self.catalog, raw, cache=cache)
            self.assertEqual(first['results'], second['results'])
            self.assertEqual(set(first['results'][0]['policy_results']), set(raw['own_policies']))
            source = root / 'request.json'
            source.write_text(json.dumps(raw))
            with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
                result = main(['--request', str(source), '--output-dir', str(root / 'saved'),
                               '--db', str(root / 'cli.sqlite3')])
            self.assertEqual(result, 0)
            saved = json.loads((root / 'saved/report.json').read_text())
            self.assertEqual(first['results'], saved['results'])
            self.assertTrue(all(c['result']['status'] == 'resolved' for c in saved['results'][0]['cells']))

    def test_joint_commitment_frozen_holdout_and_zero_error_replay(self):
        raw = self.request()
        raw['charge_strategy_mode'] = 'all_subsets'
        # A tractable three-strategy battery retains one member's two attacks.
        for build in raw['team'][1:]:
            build['charged_moves'] = build['charged_moves'][:1]
        parent = run_request(self.catalog, raw)
        self.assertEqual(len(parent['results'][0]['strategy_results']), 3)
        execution = evaluate_execution(self.catalog, parent,
            {'profiles': [{'id': 'zero'}], 'execution_seeds': [0]})
        row = execution['teams_in_frozen_discovery_order'][0]
        self.assertEqual(row['frozen_policy'], 'shield_tree_endgame_overfarm')
        selected = parent['results'][0]
        self.assertEqual([c['result'] for c in selected['cells']
                          if c['charge_allowlists'] == selected['best_tested_charge_allowlists']],
                         [c['result'] for c in row['ideal_cells']])
        self.assertEqual([c['result'] for c in row['ideal_cells']],
                         [c['result'] for c in row['profiles'][0]['cells']])
        later = {'format_id': raw['format_id'], 'scenarios': deepcopy(raw['scenarios']),
                 'opponent_policies': ['shield_tree_endgame'], 'seeds': [1]}
        for scenario in later['scenarios']:
            scenario['id'] = 'later-' + scenario['id']
            scenario['team'].reverse()
        held = evaluate_frozen(self.catalog, parent, later)
        frozen = held['results_in_frozen_discovery_order_not_test_ranked'][0]
        self.assertEqual(frozen['best_tested_policy'], 'shield_tree_endgame_overfarm')
        self.assertEqual(frozen['best_tested_charge_allowlists'], selected['best_tested_charge_allowlists'])
        self.assertFalse(parent['human_behavior_model_used'])
        self.assertFalse(held['eligible_for_strategic_ranking'])


if __name__ == '__main__':
    unittest.main()

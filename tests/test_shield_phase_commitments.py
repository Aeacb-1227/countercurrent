"""Build ranking under shield-phase commitments, separate from fixed-policy losses.

The default full-equipment score can still fall when a second charged move is
added. Shield-phase search keeps every static subset, so its selected
lower-bound objective cannot fall below those subsets. It does not exhaust
bait counts, catches, farms, endgames, or optimal human play.
"""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from countercurrent.catalog import Catalog
from countercurrent.charge_strategy import compare_charge_strategies
from countercurrent.execution_sensitivity import evaluate_execution
from countercurrent.experiment_cache import ExperimentCache, digest
from countercurrent.experiments import experiment_request, parse_team, team_json
from countercurrent.rulesets import ruleset_preflight
from countercurrent.strategy_space import battle_charge_moves, charge_masks, mask_count_bound
from countercurrent.validation import evaluate_frozen
from countercurrent.workspace_state import validate_value
from test_experiments import team

ROOT = Path(__file__).resolve().parents[1]


def objective(row):
    return row['robust_tested_policy_lower_bound'], row['battery_utility_bounds'][0]


def base_request():
    raw = json.loads((ROOT / 'examples/charge-strategy-hypothesis.json').read_text())
    raw.pop('schema_version')
    raw.pop('restricted_charged_moves')
    raw.pop('max_cells', None)
    raw.update(mode='review', alternatives=[], max_candidates=1, own_policies=['shield_tree_cheap'],
               opponent_policies=['shield_tree_cheap'], seeds=[0], max_battles=1000)
    return raw


class ShieldPhaseCommitmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def test_commitment_counts_match_the_declared_bounds(self):
        self.assertEqual(len(charge_masks(None, 'shield_phases', equipped=(('A', 'B'),) * 3)), 729)
        self.assertEqual(len(charge_masks(None, 'shield_phases', equipped=(('A', 'B', 'C'), ('A',), ('B',)))), 49)
        self.assertEqual(mask_count_bound('shield_phases', {}), 729)
        self.assertEqual(mask_count_bound('shield_phases', {'mega_allowed': True}), 3969)
        self.assertEqual(mask_count_bound('all_subsets', {}), 27)
        self.assertEqual(mask_count_bound('full_equipment', {}), 1)
        raw = base_request()
        ruleset = ruleset_preflight(raw, catalog=self.catalog)
        full = battle_charge_moves(self.catalog, parse_team(self.catalog, raw['team']), ruleset=ruleset)
        self.assertEqual(len(charge_masks(None, 'shield_phases', equipped=full)), 9)

    def test_default_full_equipment_can_still_rank_the_added_move_lower(self):
        richer = {**base_request(), 'charge_strategy_mode': 'full_equipment'}
        poorer = deepcopy(richer)
        poorer['team'][0]['charged_moves'] = ['EARTHQUAKE']
        added = experiment_request(self.catalog, richer)['results'][0]
        restricted = experiment_request(self.catalog, poorer)['results'][0]
        self.assertLess(objective(added), objective(restricted))
        self.assertNotIn('best_tested_charge_phases', added)
        self.assertNotIn('strategy_results', added)

    def test_shield_phases_are_not_worse_than_static_subsets_or_the_one_move_build(self):
        richer = {**base_request(), 'charge_strategy_mode': 'shield_phases'}
        static = {**base_request(), 'charge_strategy_mode': 'all_subsets'}
        one_move = deepcopy(richer)
        one_move['team'][0]['charged_moves'] = ['EARTHQUAKE']
        one_move['charge_strategy_mode'] = 'full_equipment'
        phased = experiment_request(self.catalog, richer)
        row = phased['results'][0]
        static_row = experiment_request(self.catalog, static)['results'][0]
        restricted = experiment_request(self.catalog, one_move)['results'][0]
        self.assertTrue(row['shield_phase_objective_not_worse_than_static'])
        self.assertGreaterEqual(objective(row), objective(static_row))
        self.assertGreaterEqual(objective(row), objective(restricted))
        self.assertEqual(row['team'][0]['charged_moves'], ['ACID_SPRAY', 'EARTHQUAKE'])
        self.assertEqual(row['best_tested_charge_allowlists'][0], ['EARTHQUAKE'])
        self.assertNotIn('best_tested_charge_phases', row)
        tied_phase = any(strategy.get('charge_phases') and
                         strategy['battery_utility_bounds'][0] == row['battery_utility_bounds'][0]
                         for strategy in row['strategy_results'])
        self.assertTrue(tied_phase)
        self.assertLess(row['full_equipment_policy_results']['shield_tree_cheap']['battery_utility_bounds'][0],
                        row['battery_utility_bounds'][0])
        self.assertFalse(phased['contingent_strategy_space_exhausted'])
        self.assertEqual((len(row['strategy_results']), row['total_cells']), (9, 18))
        for strategy in row['strategy_results']:
            if 'charge_phases' not in strategy:
                self.assertGreaterEqual(objective(row), (
                    strategy['worst_opponent_policy_lower_bound'], strategy['battery_utility_bounds'][0]))

    def test_explicit_phase_commitment_is_frozen_for_holdout_and_execution(self):
        raw = base_request()
        raw['charge_phases'] = [
            {'shielded': ['ACID_SPRAY'], 'open': ['EARTHQUAKE']},
            {'shielded': ['ROCK_SLIDE'], 'open': ['ROCK_SLIDE']},
            {'shielded': ['SKY_ATTACK'], 'open': ['SKY_ATTACK']},
        ]
        parent = experiment_request(self.catalog, raw)
        row = parent['results'][0]
        self.assertEqual(row['total_cells'], 2)
        self.assertEqual(row['best_tested_charge_phases'], raw['charge_phases'])
        self.assertNotIn('best_tested_charge_allowlists', row)
        later = {'format_id': raw['format_id'], 'scenarios': deepcopy(raw['scenarios']),
                 'opponent_policies': ['shield_tree_cheap'], 'seeds': [0]}
        later['scenarios'][0]['id'] = 'later'
        later['scenarios'][0]['team'].reverse()
        held = evaluate_frozen(self.catalog, parent, later)
        frozen = held['results_in_frozen_discovery_order_not_test_ranked'][0]
        self.assertEqual(frozen['best_tested_charge_phases'], raw['charge_phases'])
        self.assertEqual(frozen['total_cells'], 2)
        execution = evaluate_execution(self.catalog, parent, {'profiles': [{'id': 'zero'}], 'execution_seeds': [0]})
        practical = execution['teams_in_frozen_discovery_order'][0]
        self.assertEqual(practical['frozen_charge_phases'], raw['charge_phases'])
        self.assertEqual([cell['result'] for cell in practical['ideal_cells']],
                         [cell['result'] for cell in practical['profiles'][0]['cells']])
        self.assertEqual(practical['ideal_utility_bounds'], row['battery_utility_bounds'])

    def test_phase_budget_and_malformed_commitments_fail_before_cells(self):
        raw = {**base_request(), 'charge_strategy_mode': 'shield_phases', 'max_battles': 17}
        with patch('countercurrent.experiments.battle_cell') as battle:
            with self.assertRaisesRegex(ValueError, '18 cells'):
                experiment_request(self.catalog, raw)
            battle.assert_not_called()
        rejected = base_request()
        rejected['charge_phases'] = [
            {'shielded': ['SURF'], 'open': ['EARTHQUAKE']},
            {'shielded': ['ROCK_SLIDE'], 'open': ['ROCK_SLIDE']},
            {'shielded': ['SKY_ATTACK'], 'open': ['SKY_ATTACK']},
        ]
        combined = {**base_request(), 'charge_allowlists': [['EARTHQUAKE'], ['ROCK_SLIDE'], ['SKY_ATTACK']],
                    'charge_phases': rejected['charge_phases']}
        for change in (rejected, combined, {**base_request(), 'charge_strategy_mode': 'shield_phases', 'mode': 'search'}):
            with self.subTest(change=sorted(change)), patch('countercurrent.experiments.battle_cell') as battle:
                with self.assertRaises(ValueError):
                    experiment_request(self.catalog, change)
                battle.assert_not_called()

    def test_comparator_keeps_the_fixed_policy_loss_inside_the_phase_space(self):
        raw = json.loads((ROOT / 'examples/charge-strategy-hypothesis.json').read_text())
        raw.update(charge_strategy_mode='shield_phases', own_policies=['shield_tree_cheap'],
                   opponent_policies=['shield_tree_cheap'], seeds=[0])
        report = compare_charge_strategies(self.catalog, raw)
        self.assertEqual(report['equipped_move_subsets'], 9)
        self.assertTrue(report['shield_phase_commitments_exhausted'])
        self.assertFalse(report['contingent_strategy_space_exhausted'])
        self.assertTrue(report['expanded_objective_not_worse_than_restricted'])
        self.assertTrue(report['shield_phase_objective_not_worse_than_static'])
        fixed = report['fixed_policy_comparisons'][0]
        self.assertLess(fixed['paired_delta_bounds_same_policy'][0], 0)
        rows = {row['strategy_id']: row for row in report['strategy_results']}
        self.assertGreater(objective_strategy(rows[fixed['restricted_strategy_id']]),
                           objective_strategy(rows[fixed['all_equipped_strategy_id']]))
        chosen = rows[report['expanded_best_strategy_id']]
        self.assertEqual(chosen['allowed_charged_moves'][0], ['EARTHQUAKE'])
        self.assertFalse(chosen.get('charge_phases'))

    def test_saved_selection_can_store_one_phase_commitment(self):
        build = team_json(parse_team(self.catalog, team()))
        row = {'team_id': digest(build), 'format_id': 'great-hypothesis', 'team': build,
               'charge_phases': [
                   {'shielded': ['AQUA_TAIL'], 'open': ['STONE_EDGE']},
                   {'shielded': ['ROCK_SLIDE'], 'open': ['SUPER_POWER']},
                   {'shielded': ['SKY_ATTACK'], 'open': ['DRAGON_PULSE']}]}
        validate_value('teams', [row], catalog=self.catalog)
        row['charge_allowlists'] = [['AQUA_TAIL'], ['ROCK_SLIDE'], ['SKY_ATTACK']]
        with self.assertRaisesRegex(ValueError, 'both'):
            validate_value('teams', [row])
        row.pop('charge_allowlists')
        row['charge_phases'][0]['open'] = ['EARTHQUAKE']
        with self.assertRaises(ValueError):
            validate_value('teams', [row])

    def test_mega_phase_inventory_includes_the_extra_attack_without_battles(self):
        team_raw = [
            {'species_id': 'greninja_mega', 'fast_move': 'WATER_SHURIKEN',
             'charged_moves': ['AERIAL_ACE', 'HYDRO_CANNON'], 'mega_level': 1},
            {'species_id': 'mimikyu', 'fast_move': 'SHADOW_CLAW', 'charged_moves': ['SHADOW_SNEAK']},
            {'species_id': 'forretress', 'fast_move': 'VOLT_SWITCH', 'charged_moves': ['SAND_TOMB']},
        ]
        applied = ruleset_preflight({
            'format_id': 'Mega Halloween Cup', 'ruleset_id': 'mega_halloween_1500_v1',
            'mode': 'review', 'team': team_raw,
            'scenarios': [{'id': 'mirror', 'basis': 'hypothesis', 'team': team_raw}]}, catalog=self.catalog)
        full = battle_charge_moves(self.catalog, parse_team(self.catalog, team_raw), ruleset=applied)
        masks = charge_masks(None, 'shield_phases', equipped=full)
        self.assertEqual(len(masks), 49)
        self.assertTrue(any('SURF_PLUS' in pair[0] or 'SURF_PLUS' in pair[1] for commitment in masks for pair in commitment))


def objective_strategy(row):
    return row['robust_tested_strategy_lower_bound'], row['battery_utility_bounds'][0]


if __name__ == '__main__':
    unittest.main()

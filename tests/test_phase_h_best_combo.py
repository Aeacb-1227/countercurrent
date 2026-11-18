"""Controlled full-battery outcomes expose equipment and order selection bias."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from countercurrent.adaptive_search import MemoryCells
from countercurrent.catalog import Catalog
from countercurrent.coverage_history import combine_discovery, continuation_request
from countercurrent.experiments import Build
from countercurrent.experiment_cache import digest
from countercurrent.run_search import budget_request, run_request
from tests.test_experiments import team


class BestComboTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def setUp(self):
        self.a = Build('altaria', 'DRAGON_BREATH', ('SKY_ATTACK',))
        self.b = Build('azumarill', 'BUBBLE', ('ICE_BEAM',))
        self.c = Build('melmetal', 'THUNDER_SHOCK', ('DYNAMIC_PUNCH',))
        self.d = Build('talonflame', 'INCINERATE', ('FLY',))
        self.e = Build('mimikyu', 'SHADOW_CLAW', ('PLAY_ROUGH',))
        self.strong = Build('talonflame', 'INCINERATE', ('BRAVE_BIRD', 'FLY'))
        self.kits = [self.a, self.b, self.c, self.d, self.e, self.strong]
        self.request = dict(
            mode='search', format_id='great', max_candidates=3, workers=1,
            search_seed=17, seeds=[0, 1], own_policies=['shield_tree_lookahead'],
            opponent_policies=['experienced'], best_combo=True, leaderboard_size=1,
            candidate_species=[b.species_id for b in self.kits[:-1]],
            anchors=[self.a.json() | {'lock_moves': True}, self.b.json() | {'lock_moves': True}],
            scenarios=[dict(id='known', team=team(), basis='hypothesis')],
        )

    def play(self, utility, *, request=None, wrapper=False, seeds=(), rankings=None, previous=None,
             across_policies=False, cache=None):
        groups = {}
        census = []
        for build in self.kits:
            dex = self.catalog.species[build.species_id]['dex']
            if dex not in groups:
                census.append(dict(species_id=build.species_id, source_loadouts=0,
                                   modelable_loadouts=0, exceptions={}))
                groups[dex] = []
            groups[dex].append(build)
            row = next(row for row in census if row['species_id'] == build.species_id)
            for key in ('source_loadouts', 'modelable_loadouts'):
                row[key] += 1

        def result(catalog, own, opponent, pa, pb, seed, tie, cap, cpms, **kwargs):
            value = utility(own, seed, tie, pa) if across_policies else utility(own, seed, tie)
            return dict(
                utility=value, winner={1: 'a', 0: 'b', .5: None, None: None}[value],
                reason='turn_cap' if value is None else 'faint',
                status='incomplete' if value is None else 'resolved', turns=1 if value is not None else cap,
                events=[], remaining_hp={'a': [int(value in (1, None)), 0, 0],
                                         'b': [int(value in (0, None)), 0, 0]},
                eligible_for_strategic_ranking=False,
            )

        request = deepcopy(request or self.request)
        if wrapper:
            request = {'experiment': request, 'rounds': 3}
            if seeds:
                request['initial_teams'] = [[b.json() for b in t] for t in seeds]
        with (patch('countercurrent.experiments.source_pool', return_value=(groups, census)),
              patch('countercurrent.adaptive_search.source_pool', return_value=(groups, census)),
              patch('countercurrent.opponent_moveset_pool.load_rankings', return_value=rankings or {}),
              patch('countercurrent.experiments.battle_cell', side_effect=result)):
            if previous is None:
                return run_request(self.catalog, request, cache=cache)
            effective = continuation_request(self.catalog, request, previous)
            current = run_request(self.catalog, effective)
            return combine_discovery(self.catalog, current, previous, effective)

    def utility(self, own, seed, tie):
        if self.c in own:
            return int((seed, tie) != (1, 'b'))
        return int(self.strong in own and own[0] == self.b)

    def test_ranking_uses_best_kit_and_all_orders_instead_of_first_configuration(self):
        report = self.play(self.utility, wrapper=True)
        self.assertEqual([r['battery_utility_bounds'][0] for r in report['results']], [1, .75])
        self.assertEqual(report['results'][0]['team'][0], self.b.json())
        self.assertIn(self.strong.json(), report['results'][0]['team'])
        audit = report['best_combo_comparison']
        self.assertEqual(audit['planned_combinations'], 24)
        self.assertEqual(audit['planned_cells'], 96)
        self.assertEqual(len({r['trio_id'] for r in report['results']}), 2)
        self.assertEqual(len(audit['pruned_trios']), 1)
        self.assertAlmostEqual(audit['pruned_trios'][0]['optimistic_bound'], .5)
        self.assertTrue(audit['pruned_combinations'])
        self.assertTrue(all(row['cutoff_lower_bound'] == 1 for row in audit['pruned_combinations']))

    def test_screen_keeps_unrun_and_unresolved_wins_in_late_combo_bound(self):
        def utility(own, seed, tie):
            if self.c in own:
                return 1
            if self.strong in own and own[0] == self.b:
                return None if seed == 0 and tie == 'a' else 1
            return 0

        report = self.play(utility)
        self.assertEqual(report['results'][1]['battery_utility_bounds'], [.75, 1])
        self.assertIn(self.strong.json(), report['results'][1]['team'])
        audit = report['best_combo_comparison']
        self.assertEqual(audit['pruned_trios'][0]['cutoff_lower_bound'], 1)
        self.assertEqual(audit['safe_margin'], .01)
        self.assertTrue(all(row['optimistic_bound'] < row['cutoff_lower_bound'] - .01
                            for row in audit['pruned_trios']))
        self.assertEqual(report['results'][1]['resolved_cells'], 3)

    def test_determinism_and_distinct_seeded_trios(self):
        req = self.request | {'max_candidates': 2}
        first = self.play(self.utility, request=req, wrapper=True, seeds=[(self.d, self.a, self.b)])
        second = self.play(self.utility, request=req, wrapper=True, seeds=[(self.d, self.a, self.b)])
        self.assertEqual(first['results'], second['results'])
        self.assertEqual(first['best_combo_comparison'], second['best_combo_comparison'])
        self.assertEqual(first['coverage']['evaluated_candidate_teams'], 2)
        ids = {r['team_id'] for r in first['best_combo_comparison']['other_tested_results']}
        ids.update(r['team_id'] for r in first['results'])
        self.assertIn(first['optimization']['initial_team_ids'][0], ids)

    def test_screening_matches_full_enumeration_for_the_leaders(self):
        screened = self.play(self.utility)
        exhaustive = self.play(self.utility, request=self.request | {'best_combo_pruning': False})
        self.assertEqual(exhaustive['battery_cells'], 96)
        self.assertLess(screened['battery_cells'], exhaustive['battery_cells'])
        keys = ('trio_id', 'team_id', 'team', 'battery_utility_bounds')
        self.assertEqual([{k: row[k] for k in keys} for row in screened['results']],
                         [{k: row[k] for k in keys} for row in exhaustive['results'][:2]])

    def test_warm_cache_does_not_change_which_trios_survive(self):
        def utility(own, seed, tie):
            if self.c in own:
                return int((seed, tie) != (1, 'b'))
            return int(self.strong in own and own[0] == self.b and (seed, tie) == (0, 'a'))

        cache = MemoryCells()
        self.play(utility, request=self.request | {'best_combo_pruning': False}, cache=cache)
        cold = self.play(utility)
        warm = self.play(utility, cache=cache)
        self.assertGreater(cache.hits, 0)
        self.assertEqual(cold['results'], warm['results'])
        self.assertEqual(cold['best_combo_comparison'], warm['best_combo_comparison'])
        self.assertEqual([row['battery_utility_bounds'][0] for row in warm['results']], [.75, .25])

    def test_optimistic_bound_includes_unselected_policy(self):
        def utility(own, seed, tie, policy):
            return None if policy == 'shield_tree_cheap' else .5

        req = self.request | {'own_policies': ['shield_tree_lookahead', 'shield_tree_cheap']}
        report = self.play(utility, request=req, across_policies=True)
        self.assertTrue(all(row['battery_utility_bounds'] == [.5, .5] for row in report['results']))
        self.assertTrue(all(row['optimistic_bound'] == 1 for row in
                            report['best_combo_comparison']['trio_bounds']))

    def test_viable_moves_include_cutoff_singles_pairs_and_out_of_cutoff_recommendation(self):
        peck = Build('talonflame', 'PECK', ('FIRE_BLAST',))
        below_cutoff = Build('talonflame', 'STEEL_WING', ('FIRE_BLAST',))
        second_single = Build('talonflame', 'INCINERATE', ('BRAVE_BIRD',))
        self.kits += [peck, below_cutoff, second_single]
        rankings = {'talonflame': {
            'moveset': ['PECK', 'FIRE_BLAST'],
            'moves': {'fastMoves': [{'moveId': 'INCINERATE', 'uses': 100},
                                    {'moveId': 'PECK', 'uses': 9},
                                    {'moveId': 'STEEL_WING', 'uses': 8}],
                      'chargedMoves': [{'moveId': 'FLY', 'uses': 100},
                                       {'moveId': 'BRAVE_BIRD', 'uses': 10},
                                       {'moveId': 'FIRE_BLAST', 'uses': 1}]},
        }}
        req = self.request | {'best_combo_pruning': False,
                              'anchors': [row | {'slot': i} for i, row in enumerate(self.request['anchors'])]}
        report = self.play(self.utility, request=req, rankings=rankings)
        rows = report['results'] + report['best_combo_comparison']['other_tested_results']
        self.assertEqual({digest(row['team'][2]) for row in rows},
                         {digest(b.json()) for b in [self.c, self.d, self.e, self.strong, peck, second_single]})
        self.assertEqual(report['best_combo_comparison']['planned_combinations'], 6)

    def test_continuation_deduplicates_trios_and_preserves_screened_form_coverage(self):
        # Exercise two matched reports that retain different exact configs
        # for the same trio, then verify the stronger one is regraded.
        def alternate(own, seed, tie):
            if self.d in own and own[0] == self.a:
                return int((seed, tie) != (1, 'b'))
            return 0

        prior = self.play(alternate)
        current = self.play(self.utility, previous=prior)
        self.assertEqual([r['battery_utility_bounds'][0] for r in current['results']], [1, .75, 0])
        self.assertEqual(len({r['trio_id'] for r in current['results']}), 3)
        self.assertEqual(prior['results'][0]['trio_id'], current['results'][0]['trio_id'])
        self.assertNotEqual(prior['results'][0]['team_id'], current['results'][0]['team_id'])
        self.assertEqual(current['best_combo_comparison']['scope'], 'current_batch')
        self.assertIn(self.e.species_id, current['coverage']['form_coverage']['cumulative_represented_form_ids'])

    def test_plan_includes_every_combo_and_commitment_and_fails_before_battles(self):
        req = self.request | {'charge_strategy_mode': 'all_subsets', 'max_battles': 1}
        with self.assertRaisesRegex(ValueError, 'Battery requires 144 cells.*max_battles=1'):
            self.play(lambda *_: self.fail('budget preflight ran a battle'), request=req)

    def test_default_open_budget_has_no_legacy_fixed_ceiling(self):
        with open('examples/agent-open.json') as stream:
            request = json.load(stream)
        broad = budget_request(request, 'broad')['request']['experiment']
        self.assertEqual(broad['max_candidates'], 5)
        self.assertNotIn('max_battles', broad)
        broad['best_combo'] = False
        legacy = budget_request({'experiment': broad}, 'broad')['experiment']
        self.assertEqual(legacy['max_battles'], 2_000_000)

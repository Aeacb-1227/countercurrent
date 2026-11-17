"""Verified compositions, exact-form recommended equipment, and viable niches."""
import csv
import json
from pathlib import Path
import unittest

from countercurrent.catalog import Catalog
from countercurrent.experiments import Build, parse_scenarios
from countercurrent.opponent_moveset_pool import expand_scenarios, load_rankings
from countercurrent.verified_meta import verified_scenarios

ROOT = Path(__file__).resolve().parents[1]


class VerifiedMetaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog.pinned()

    def test_open_gl_every_member_traces_to_exact_source_row(self):
        scenarios, audit = verified_scenarios(self.catalog, 'great')
        self.assertEqual(len(scenarios), 6)
        self.assertEqual(audit['observation_count'], 6)
        self.assertEqual(audit['format_id'], 'great')
        for scenario in scenarios:
            self.assertEqual(scenario['basis'], 'observed_complete_team')
            for citation in scenario['source']:
                with (ROOT / citation['path']).open() as stream:
                    rows = list(csv.DictReader(stream))
                row = rows[citation['row'] - 2]
                self.assertEqual(row['format_id'], 'great')
                self.assertEqual(row['battle_id'], citation['battle_id'])
                self.assertEqual([b['species_id'] for b in scenario['team']], citation['species_ids'])
                self.assertEqual(citation['observed_tokens'], [row[k] for k in ('opp_lead','opp_second','opp_third')])
        self.assertEqual(sum(s['weight'] for s in scenarios), 6)
        parsed = parse_scenarios(self.catalog, scenarios)
        expanded, pool = expand_scenarios(self.catalog, parsed, {'enabled': True})
        self.assertAlmostEqual(sum(s[2] for s in expanded), 6)
        self.assertEqual(pool['source']['download_date'], '2026-11-16')
        self.assertEqual(len(pool['source']['sha256']), 64)

    def test_automatic_guided_battery_uses_observations_not_invented_teams(self):
        from countercurrent.guided_search import sample_opponents
        from unittest.mock import patch
        # A source pool with only an unrelated species must not generate an
        # opponent. All compositions must still trace to verified observations.
        from countercurrent.experiments import source_pool
        own_pool = source_pool(self.catalog, ['pikachu'])
        with patch('countercurrent.guided_search.source_pool', return_value=own_pool):
            scenarios, _, generation = sample_opponents(self.catalog, {
                'experiment': {'format_id': 'great'}, 'scenario_count': 2})
        self.assertTrue(all(s['basis'] == 'observed_complete_team' for s in scenarios))
        self.assertEqual(generation['method'], 'verified_complete_team_observations')
        self.assertTrue(all(s['source'] for s in scenarios))

    def test_no_format_data_fails_without_padding(self):
        with self.assertRaisesRegex(ValueError, 'No verified complete teams.*ultra'):
            verified_scenarios(self.catalog, 'ultra')

    def test_meta_is_rankings_recommendation_never_callers_junk(self):
        scenarios = [('fixture', (Build('melmetal', 'THUNDER_SHOCK', ('FLASH_CANNON', 'HYPER_BEAM')),), 1, 'hypothesis')]
        expanded, pool = expand_scenarios(self.catalog, scenarios, {'enabled': True, 'max_per_member': 10})
        recommendation = load_rankings()['melmetal']['moveset']
        self.assertEqual(expanded[0][1][0].fast_move, recommendation[0])
        self.assertEqual(set(expanded[0][1][0].charged_moves), set(recommendation[1:]))
        self.assertAlmostEqual(expanded[0][2], .75)
        self.assertTrue(pool['source']['provenance_sha256_verified'])
        rankings = load_rankings()['melmetal']['moves']
        for _, team, _, _ in expanded[1:]:
            for slot, moves in [('fastMoves', [team[0].fast_move]), ('chargedMoves', team[0].charged_moves)]:
                uses = {r['moveId']: r['uses'] for r in rankings[slot]}
                for move in moves:
                    self.assertGreaterEqual(uses[move], .1 * max(uses.values()))
                    self.assertIn(move, self.catalog.species['melmetal'][slot])
            self.assertNotIn('FLASH_CANNON', team[0].charged_moves)
        self.assertAlmostEqual(sum(s[2] for s in expanded), 1)

    def test_missing_exact_form_never_keeps_unverified_equipment(self):
        scenarios = [('fixture', (Build('melmetal', 'THUNDER_SHOCK', ('HYPER_BEAM',)),), 1, 'hypothesis')]
        with self.assertRaisesRegex(ValueError, 'No pinned recommended moveset.*melmetal'):
            expand_scenarios(self.catalog, scenarios, {'enabled': True}, rankings={})

    def test_rankings_bytes_must_match_pinned_provenance(self):
        import tempfile
        from unittest.mock import patch
        from countercurrent.opponent_moveset_pool import RANKINGS_PATH
        with tempfile.TemporaryDirectory() as directory:
            changed = Path(directory)/'rankings.json'
            changed.write_bytes(RANKINGS_PATH.read_bytes()+b'\n')
            with patch('countercurrent.opponent_moveset_pool.RANKINGS_PATH', changed):
                with self.assertRaisesRegex(ValueError, 'rankings.*provenance'):
                    load_rankings()

    def test_saved_verified_report_retains_counts_citations_and_equipment_assumptions(self):
        from countercurrent.run_search import run_request, summarize
        scenarios, _ = verified_scenarios(self.catalog, 'great')
        report = run_request(self.catalog, dict(mode='review',format_id='great',
            opponent_source='verified',team=scenarios[0]['team'],max_candidates=1,
            own_policies=['shield_tree_cheap'],opponent_policies=['experienced'],
            seeds=[0],workers=1,max_turns=1,opponent_moveset_pool={'enabled':True}))
        self.assertEqual(report['verified_meta']['observation_count'],6)
        self.assertEqual(len(report['opponent_sources']),6)
        self.assertEqual(report['scenario_weight_basis'],'verified_observed_sample_counts_not_population_priors')
        self.assertTrue(all(row['source'] for row in report['opponent_sources'].values()))
        summary = summarize(self.catalog,report)
        self.assertIn('2026-10-13-reported-opponents.csv',summary)
        self.assertIn('sha256=',summary)
        self.assertIn('niche cutoff=0.1',summary)

    def test_default_open_examples_request_pinned_gl_evidence(self):
        for filename, source in [('agent-open.json', 'weighted_evidence'),
                                 ('agent-open-verified.json', 'verified')]:
            request = json.loads((ROOT / 'examples' / filename).read_text())['request']['experiment']
            self.assertEqual(request['format_id'], 'great')
            self.assertEqual(request['opponent_source'], source)
            self.assertNotIn('scenarios', request)

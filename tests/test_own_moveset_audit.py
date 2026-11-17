"""Synthetic scalar fixture: own equipment wins by simulation, not recommendation."""
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

from countercurrent.catalog import Catalog
from countercurrent.experiments import experiment_request
from countercurrent.opponent_moveset_pool import load_rankings


def fixture():
    catalog = Catalog.pinned().snapshot()
    catalog.species['quagsire']['fastMoves'] = ['MUD_SHOT', 'WATER_GUN']
    catalog.species['quagsire']['chargedMoves'] = ['AQUA_TAIL', 'STONE_EDGE']
    # Synthetic scalars make the ranked fast lose and a legal alternative win.
    # Exact species/move IDs remain source legal; no rankings file is edited.
    for mid in ('MUD_SHOT', 'AQUA_TAIL', 'STONE_EDGE'):
        catalog.moves[mid]['power'] = 0
    catalog.moves['MUD_SHOT']['energyGain'] = 1
    catalog.moves['WATER_GUN']['power'] = 1000
    partners = [
        dict(species_id='magikarp', fast_move='SPLASH', charged_moves=['STRUGGLE'],
             ivs=[0, 0, 0], level=1),
        dict(species_id='caterpie', fast_move='TACKLE', charged_moves=['STRUGGLE'],
             ivs=[0, 0, 0], level=1),
    ]
    opponent = [
        dict(species_id='charizard', fast_move='FIRE_SPIN', charged_moves=['DRAGON_CLAW']),
        dict(species_id='ninetales', fast_move='EMBER', charged_moves=['WEATHER_BALL_FIRE']),
        dict(species_id='talonflame', fast_move='INCINERATE', charged_moves=['FLY']),
    ]
    request = dict(
        mode='search', format_id='great-hypothesis',
        candidate_species=['quagsire', 'magikarp', 'caterpie'],
        anchors=[dict(species_id='quagsire', slot=0),
                 *[dict(**build, slot=i+1, lock_moves=True) for i, build in enumerate(partners)]],
        max_candidates=12, workers=1, own_policies=['shield_tree_cheap'],
        opponent_policies=['shield_tree_cheap'], seeds=[0], shield_error_rates={'own': 0},
        scenarios=[dict(id='synthetic-fire-fixture', basis='hypothesis', team=opponent)])
    return catalog, request


class OwnMovesetAuditTests(unittest.TestCase):
    def test_legal_alternative_beats_recommended_with_complete_score_evidence(self):
        from countercurrent.run_search import summarize
        from countercurrent.adaptive_search import optimize_request
        catalog, request = fixture()
        # Opponent recommendation construction must never select own kits.
        with patch('countercurrent.opponent_moveset_pool.recommended_build', side_effect=AssertionError('own recommendation leak')):
            report=experiment_request(catalog,request)
            optimized=optimize_request(catalog,{'experiment':request,'rounds':2})
        self.assertEqual(report['coverage']['evaluated_candidate_teams'],6)
        self.assertEqual(report['results'][0]['team'][0]['fast_move'],'WATER_GUN')
        self.assertEqual(optimized['results'][0]['team'][0]['fast_move'],'WATER_GUN')
        self.assertEqual(report['results'][0]['battery_utility_bounds'],[1,1])
        recommended=load_rankings()['quagsire']['moveset']
        meta=next(row for row in report['results'] if row['team'][0]['fast_move']==recommended[0]
                  and set(row['team'][0]['charged_moves'])==set(recommended[1:]))
        self.assertEqual(meta['battery_utility_bounds'],[0,0])
        for member in report['results'][0]['member_moveset_evidence']:
            self.assertTrue(member['evaluated_alternatives'])
            for alternative in member['evaluated_alternatives']:
                self.assertTrue(alternative['contexts'])
                self.assertTrue(all('battery_utility_bounds' in context for context in alternative['contexts']))
        evidence=report['results'][0]['member_moveset_evidence'][0]['evaluated_alternatives']
        self.assertEqual(len(evidence),6)
        self.assertEqual({row['build']['fast_move'] for row in evidence},{'WATER_GUN','MUD_SHOT'})
        text=summarize(catalog,report)
        self.assertIn('Evaluated moveset alternatives',text)
        self.assertIn('WATER_GUN',text)
        self.assertIn('MUD_SHOT',text)
        self.assertIn('Off-meta viable teams',text)

    def test_atlas_restores_all_loadouts_and_refinement_keeps_alternative(self):
        from countercurrent.loadout_atlas import LoadoutAtlas
        from countercurrent.run_search import run_request
        from countercurrent.coverage_history import refinement_request
        catalog, request=fixture()
        with tempfile.TemporaryDirectory() as directory, LoadoutAtlas(Path(directory)/'atlas.sqlite3') as atlas:
            atlas.build(catalog,species_ids=request['candidate_species'])
            report=run_request(catalog,request,loadout_atlas=atlas)
        self.assertEqual(len(report['results']),6)
        self.assertEqual(report['results'][0]['team'][0]['fast_move'],'WATER_GUN')
        self.assertEqual(len(report['results'][0]['member_moveset_evidence'][0]['evaluated_alternatives']),6)
        refined, _=refinement_request(catalog,request,report)
        again=run_request(catalog,refined)
        self.assertTrue(any(row['team']==report['results'][0]['team'] for row in again['results']))
        self.assertEqual(again['results'][0]['battery_utility_bounds'],[1,1])

    def test_guided_mutations_and_generic_runner_retain_simulated_alternative(self):
        from copy import deepcopy
        from countercurrent.guided_search import guided_request
        from countercurrent.experiments import source_pool
        from countercurrent.moveset_search import generate_moveset_mutations, apply_moveset_mutation
        from countercurrent.optimization_runner import optimize_candidates
        from countercurrent.team_optimizer import TeamCandidate, ScenarioResult
        catalog, request = fixture()
        own_pool = source_pool(catalog, request['candidate_species'])
        guided = deepcopy(request)
        guided.pop('scenarios')
        with patch('countercurrent.guided_search.source_pool', return_value=own_pool):
            report = guided_request(catalog, {'experiment': guided, 'rounds': 1, 'scenario_count': 1})
        self.assertEqual(report['results'][0]['team'][0]['fast_move'], 'WATER_GUN')
        mutations = list(generate_moveset_mutations('quagsire', ('MUD_SHOT',), ['WATER_GUN']))
        self.assertEqual(apply_moveset_mutation(('MUD_SHOT',), mutations[0]), ('WATER_GUN',))
        report = experiment_request(catalog, request)
        candidates, scores = [], {}
        for row in report['results']:
            candidate = TeamCandidate(tuple(m['species_id'] for m in row['team']),
                movesets=tuple((m['fast_move'], *m['charged_moves']) for m in row['team']))
            candidates.append(candidate)
            scores[candidate.identity()] = row['battery_utility_bounds'][0]
        result = optimize_candidates(candidates, ['same_native_battery'],
            lambda team, scenario: ScenarioResult(score=scores[team.identity()]))
        self.assertEqual(result[0].team.movesets[0][0], 'WATER_GUN')
        self.assertEqual(result[0].score, 1)

    def test_off_meta_section_uses_verified_absence_without_reranking(self):
        from countercurrent.own_search_evidence import annotate_search_evidence
        catalog,request=fixture()
        report=experiment_request(catalog,request)
        before=[row['team_id'] for row in report['results']]
        section=report['off_meta_viable_teams']
        self.assertEqual(section['definition']['rankings_top_n'],100)
        self.assertEqual(section['definition']['minimum_battery_utility_lower_bound'],.5)
        self.assertTrue(section['teams'])
        for team in section['teams']:
            self.assertTrue(team['off_meta_members'])
            for member in team['off_meta_members']:
                self.assertEqual(member['verified_usage_count'],0)
                self.assertTrue(member['rank'] is None or member['rank']>100)
                self.assertTrue(member['team_winning_scenarios'])
                self.assertIn('not isolated',member['interpretation'])
        # Annotation must also preserve a caller's deliberately reversed order.
        report['results'].reverse()
        reversed_ids = [row['team_id'] for row in report['results']]
        annotate_search_evidence(catalog, report['results'], ruleset=report['ruleset'], scenarios=[])
        self.assertEqual(reversed_ids, [row['team_id'] for row in report['results']])
        self.assertEqual(before, list(reversed(reversed_ids)))
        # A confirmed sighting prevents an absent-from-sample classification.
        from countercurrent.own_search_evidence import off_meta_definition
        self.assertFalse(off_meta_definition(200,1))
        self.assertFalse(off_meta_definition(1,0))

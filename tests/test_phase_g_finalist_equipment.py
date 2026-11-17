"""Actual native 3v3 scores select different Altaria moves with different partners."""
import unittest

from countercurrent.adaptive_search import optimize_request
from countercurrent.catalog import Catalog
from countercurrent.experiments import source_pool
from tests.test_experiments import team


class FinalistEquipmentTests(unittest.TestCase):
    def test_finalist_equipment_selection_uses_the_teammates_and_keeps_scores(self):
        catalog = Catalog.pinned()
        altaria = dict(species_id='altaria', fast_move='DRAGON_BREATH', charged_moves=['SKY_ATTACK'])
        azumarill = dict(species_id='azumarill', fast_move='BUBBLE',
                         charged_moves=['ICE_BEAM', 'PLAY_ROUGH'])
        melmetal = dict(species_id='melmetal', fast_move='THUNDER_SHOCK',
                        charged_moves=['DOUBLE_IRON_BASH', 'DYNAMIC_PUNCH'])
        opponent = [
            dict(species_id='altaria', fast_move='DRAGON_BREATH', charged_moves=['FLAMETHROWER', 'MOONBLAST']),
            dict(species_id='mimikyu', fast_move='SHADOW_CLAW', charged_moves=['PLAY_ROUGH', 'SHADOW_SNEAK']),
            dict(species_id='talonflame', fast_move='INCINERATE', charged_moves=['BRAVE_BIRD', 'FLY']),
        ]
        cases = [(azumarill, 'DRAGON_BREATH'), (melmetal, 'PECK')]
        for partner, winning_fast in cases:
            with self.subTest(partner=partner['species_id']):
                own = [altaria, partner, team()[0]]
                species = [b['species_id'] for b in own]
                groups, census = source_pool(catalog, species)
                dex = catalog.species['altaria']['dex']
                groups[dex] = [b for b in groups[dex] if b.charged_moves == ('SKY_ATTACK',)]
                anchors = [
                    dict(species_id='altaria', slot=0),
                    dict(partner, slot=1, lock_moves=True),
                    dict(team()[0], slot=2, lock_moves=True),
                ]
                experiment = dict(mode='search', format_id='great-hypothesis', anchors=anchors,
                                  candidate_species=species, max_candidates=1, workers=1, seeds=[0],
                                  own_policies=['shield_tree_lookahead'], opponent_policies=['nuke_heavy'],
                                  shield_tree={'max_depth': 0},
                                  scenarios=[dict(id='opponent', team=opponent, basis='hypothesis')])
                report = optimize_request(catalog, dict(
                    experiment=experiment, rounds=1, initial_teams=[own], finalist_movesets_per_member=1,
                    finalist_pruning=False),
                    prepared_pool=(groups, census))
                finalist = report['results'][0]
                self.assertEqual(finalist['team'][0]['fast_move'], winning_fast)
                options = finalist['member_moveset_evidence'][0]['evaluated_alternatives']
                self.assertEqual({x['build']['fast_move']: x['best_tested_team_utility_bounds'] for x in options},
                                 {name: [float(name == winning_fast)] * 2 for name in ('DRAGON_BREATH', 'PECK')})
                self.assertEqual(len(report['finalist_moveset_comparison']['other_tested_results']), 1)

"""Rankings-usage viability proxy, weighted one-member variants, and workload."""
import unittest
from unittest.mock import patch
from countercurrent.catalog import Catalog
from countercurrent.experiments import experiment_request, parse_scenarios
from countercurrent.opponent_moveset_pool import expand_scenarios, load_rankings
from countercurrent.run_search import summarize
from tests.test_experiments import request

RANKINGS = {'quagsire': {'moveset': ['MUD_SHOT','AQUA_TAIL','STONE_EDGE'], 'moves': {
    'fastMoves': [{'moveId':'MUD_SHOT','uses':100}, {'moveId':'WATER_GUN','uses':1}],
    'chargedMoves': [{'moveId':m,'uses':n} for m,n in
                     [('AQUA_TAIL',100),('STONE_EDGE',80),('EARTHQUAKE',40),
                      ('SLUDGE_BOMB',1),('JUNK_ILLEGAL',1000)]]}}}
# Other fixture members retain their exact source recommendation, with no
# artificial niche alternatives. Missing recommendations must now fail closed.
for member in request()['scenarios'][0]['team'][1:]:
    RANKINGS[member['species_id']] = {'moveset': [member['fast_move'], *member['charged_moves']]}
CONFIG = {'enabled':True, 'meta_weight':.75, 'niche_cutoff':.2, 'max_per_member':1}


def battle(catalog, own, opponent, *args, **kwargs):
    win = 'EARTHQUAKE' not in opponent[0].charged_moves
    return dict(status='resolved', reason='faint', winner='a' if win else 'b', utility=int(win),
                turns=1, events=[], remaining_hp={'a':[1,0,0] if win else [0,0,0],
                                                'b':[0,0,0] if win else [1,0,0]},
                eligible_for_strategic_ranking=False)


class OpponentMovesetPoolTests(unittest.TestCase):
    def test_declared_and_viable_exclude_junk_deterministic_weight_conservation(self):
        catalog = Catalog.pinned()
        scenarios = parse_scenarios(catalog, request()['scenarios'])
        rows, info = expand_scenarios(catalog, scenarios, CONFIG, rankings=RANKINGS)
        self.assertEqual((rows,info), expand_scenarios(catalog,scenarios,CONFIG,rankings=RANKINGS))
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0][1],scenarios[0][1])
        self.assertEqual(rows[0][2],.75)
        self.assertEqual(rows[1][2],.25)
        self.assertEqual(sum(r[2] for r in rows),scenarios[0][2])
        self.assertEqual(rows[1][1][0].fast_move,'MUD_SHOT')
        self.assertEqual(set(rows[1][1][0].charged_moves), {'AQUA_TAIL','EARTHQUAKE'})
        self.assertEqual(rows[1][1][1:],scenarios[0][1][1:])
        self.assertEqual(info['variants'][rows[1][0]]['kind'],'niche')
        many={**CONFIG,'max_per_member':2}
        rows,_ = expand_scenarios(catalog,scenarios,many,rankings=RANKINGS)
        self.assertEqual(len(rows),3)
        self.assertAlmostEqual(sum(r[2] for r in rows),1)
        with self.assertRaisesRegex(ValueError, 'No pinned recommended moveset'):
            expand_scenarios(catalog,scenarios,CONFIG,rankings={})

    def test_pinned_rankings_and_attribution(self):
        ranks = load_rankings()
        self.assertIn('melmetal',ranks)
        self.assertIn('uses',ranks['melmetal']['moves']['fastMoves'][0])

    def test_expansion_in_budget_and_niche_report(self):
        raw=request()
        raw.update(max_candidates=1,workers=1,opponent_moveset_pool=CONFIG,max_battles=3)
        with patch('countercurrent.opponent_moveset_pool.load_rankings',return_value=RANKINGS):
            with self.assertRaisesRegex(ValueError,'requires 4 cells'):
                experiment_request(Catalog.pinned(),raw)
            raw['max_battles']=4
            with patch('countercurrent.experiments.battle_cell',side_effect=battle):
                report=experiment_request(Catalog.pinned(),raw)
        row=report['results'][0]
        self.assertEqual(report['battery_cells'],4)
        self.assertEqual(row['weighted_win_rate_bounds'],[.75,.75])
        self.assertEqual(row['moveset_pool_win_rate_bounds']['niche'],[0,0])
        self.assertEqual(row['moveset_pool_win_rate_bounds']['meta'],[1,1])
        self.assertIn('Niche',summarize(Catalog.pinned(),report))

    def test_bad_config_rejected(self):
        catalog=Catalog.pinned();scenarios=parse_scenarios(catalog,request()['scenarios'])
        for config in ({'enabled':1},{'meta_weight':.4},{'meta_weight':float('nan')},
                       {'niche_cutoff':0},{'niche_cutoff':1.1},{'max_per_member':0}, {'unknown':1}):
            with self.subTest(config=config), self.assertRaises(ValueError):
                expand_scenarios(catalog,scenarios,config,rankings=RANKINGS)

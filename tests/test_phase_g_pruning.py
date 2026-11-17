"""Screened candidates use exact observations and a conservative completion bound."""
from copy import deepcopy
import unittest
from unittest.mock import patch

from countercurrent.catalog import Catalog
from countercurrent.experiment_cache import digest
from countercurrent.experiments import experiment_request, parse_team, team_json
from tests.test_experiments import request, team


class SafePruningTests(unittest.TestCase):
    def test_equivalent_full_accuracy_cells_share_a_trajectory_without_cache(self):
        catalog = Catalog.pinned()
        raw = request()
        raw.update(workers=1, alternatives=[], max_candidates=1, max_turns=1)
        raw['scenarios'].append({**raw['scenarios'][0], 'id': 'repeated-observation'})
        result = dict(status='incomplete', reason='turn_cap', winner=None, turns=1, utility=None,
                      events=[], eligible_for_strategic_ranking=False,
                      remaining_hp={'a': [1, 1, 1], 'b': [1, 1, 1]})
        with patch('countercurrent.experiments.battle_cell', return_value=result) as battle:
            report = experiment_request(catalog, raw)
        self.assertEqual(battle.call_count, 2)
        self.assertEqual(report['battery_cells'], 4)
        self.assertEqual(len(report['results'][0]['scenario_bounds']), 2)

    def test_near_cutoff_keeps_exact_scores_and_hopeless_candidate_is_logged(self):
        catalog = Catalog.pinned()
        original = team()
        near, hopeless = deepcopy(original), deepcopy(original)
        near[0]['charged_moves'] = ['AQUA_TAIL']
        hopeless[0]['charged_moves'] = ['STONE_EDGE']
        candidates = [original, near, hopeless]
        identities = [digest(team_json(parse_team(catalog, t))) for t in candidates]
        opponents = [list(original[i:] + original[:i]) for i in range(3)]
        opponents.append(list(reversed(original)))
        weights = [35, 25, 20, 20]
        raw = {**request(), 'workers': 1, 'max_candidates': 3,
               'alternatives': [near, hopeless],
               'scenarios': [dict(id=str(i), team=foe, weight=weight, basis='hypothesis')
                             for i, (foe, weight) in enumerate(zip(opponents, weights))]}
        parsed_opponents = [parse_team(catalog, foe) for foe in opponents]

        def battle(_catalog, own, opponent, *_args, **_kwargs):
            # In the top half of cells, the near option earns the 0.25
            # scenario and loses 0.35. Even winning the rest caps it at 0.65.
            slot = parsed_opponents.index(opponent)
            moves = own[0].charged_moves
            win = len(moves) == 2 or moves == ('AQUA_TAIL',) and slot > 0
            return dict(status='resolved', reason='faint', winner='a' if win else 'b',
                        turns=10, utility=int(win), events=[], eligible_for_strategic_ranking=False,
                        remaining_hp={'a': [1, 1, 1] if win else [0, 0, 0],
                                      'b': [0, 0, 0] if win else [1, 1, 1]})

        with patch('countercurrent.experiments.battle_cell', side_effect=battle):
            full = experiment_request(catalog, raw)
            screened = experiment_request(catalog, raw,
                                          screening=dict.fromkeys(identities[1:], .655))
        def scored_rows(report):
            return [{k: v for k, v in row.items() if k != 'member_moveset_evidence'}
                    for row in report['results'] if row['team_id'] != identities[2]]

        self.assertEqual(len(screened['results']), 2)
        self.assertEqual(scored_rows(screened), scored_rows(full))
        self.assertEqual(full['battery_cells'], 24)
        self.assertEqual(screened['battery_cells'], 20)
        audit = screened['pruning']
        self.assertEqual(audit['safe_margin'], .01)
        excluded = audit['dropped'][0]
        self.assertEqual(excluded['team_id'], identities[2])
        self.assertAlmostEqual(excluded['optimistic_bound'], .4)
        self.assertEqual(excluded['full_accuracy_cells'], 4)
        self.assertEqual(excluded['cutoff_lower_bound'], .655)

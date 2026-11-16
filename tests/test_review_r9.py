import copy
from types import SimpleNamespace
import unittest

from countercurrent.cup_config import DEFAULT_TEAM_MODEL
from countercurrent.exhaustive_search import _team_score


class TeamScoreTests(unittest.TestCase):
    def test_each_duel_contributes_once_and_role_means_are_reported(self):
        order = tuple(SimpleNamespace(loadout_id=name, turns_to_first_charge=5,
                                      fighter=SimpleNamespace(types=('normal',)))
                      for name in ('lead', 'switch', 'closer'))
        opponents = (SimpleNamespace(species_id='enemy'),)
        means = {(name, 'enemy'): rating for name, rating in
                 (('lead', 900), ('switch', 100), ('closer', 200))}
        focus = {(name, 'enemy'): SimpleNamespace(rating=rating, turns=10)
                 for (name, _), rating in means.items()}
        model = copy.deepcopy(DEFAULT_TEAM_MODEL)
        model.update(timing_weight=0, shared_weakness_penalty=0)
        score, detail = _team_score(order, opponents, means, focus, model)
        self.assertAlmostEqual(score, 450)
        self.assertEqual(detail['role_duel_means'],
                         {'lead': 900, 'switch': 100, 'closer': 200})
        self.assertNotIn('best_answer', model['weights'])
        # Raising the strongest duel by 100 adds only its positional weight.
        means[('lead', 'enemy')] += 100
        changed, _ = _team_score(order, opponents, means, focus, model)
        self.assertAlmostEqual(changed - score, 40)

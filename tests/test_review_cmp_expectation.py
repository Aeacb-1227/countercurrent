"""Exact CMP expectations, including repeated ties and physical 3-member paths."""
import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from countercurrent.cup_config import load_cup
from countercurrent.exhaustive_search import _identity, _init_worker, _open_cache, _score_loadout
from countercurrent.shield_duel import duel, fight_three, make_fighter
from research_engine.battle_state_core import Move


class CMPExpectationTests(unittest.TestCase):
    def pair(self, *, power=200, gain=20):
        fast = Move('FAST', 'normal', 1, energy_gain=gain, turns=1)
        charge = Move('CHARGE', 'normal', power, energy_cost=20)
        return tuple(make_fighter(name, ('normal',), 100, 100, 80, False,
                                  fast, (charge,)) for name in ('left', 'right'))

    def test_mirror_retains_both_orders_and_exact_expected_rating(self):
        a, b = self.pair()
        result = duel(a, b, start_energy_a=20, start_energy_b=20, turn_cap=1)
        self.assertEqual(result.rating, 500)
        self.assertEqual(result.cmp_tie_handling, 'expected_value')
        self.assertIsNone(result.cmp_seed)
        self.assertIsNone(result.winner)
        self.assertEqual(result.win_probability_a, 0.5)
        self.assertEqual(sum(p for p, _ in result.outcomes), 1)
        self.assertEqual({r.winner for _, r in result.outcomes}, {'a', 'b'})
        tie = result.cmp_branches[0]
        self.assertEqual(tie['a_first']['outcomes'][0]['result']['winner'], 'a')
        self.assertEqual(tie['b_first']['outcomes'][0]['result']['winner'], 'b')
        self.assertEqual(result.rating, sum(p * r.rating for p, r in result.outcomes))
        self.assertEqual(result.hp_a, sum(p * r.hp_a for p, r in result.outcomes))

    def test_every_tie_branches_independently_and_identical_states_merge(self):
        a, b = self.pair(power=80)
        result = duel(a, b, start_energy_a=40, start_energy_b=40, turn_cap=2)
        self.assertEqual(result.rating, 500)
        self.assertEqual(result.cmp_ties, 2)
        self.assertEqual(len(result.cmp_branches), 2)
        first = result.cmp_branches[0]
        for order in ('a_first', 'b_first'):
            self.assertEqual({row['result']['winner'] for row in first[order]['outcomes']}, {'a', 'b'})
            self.assertEqual(first[order]['win_probability_a'], 0.5)
        self.assertEqual(first['a_first']['next_tie'], first['b_first']['next_tie'])
        from dataclasses import replace
        a, b = self.pair(power=1, gain=100)
        many = duel(replace(a, hp=10000), replace(b, hp=10000),
                    start_energy_a=100, start_energy_b=100, turn_cap=40)
        self.assertEqual(many.rating, 500)
        self.assertGreater(many.cmp_ties, 20)
        self.assertEqual(len(many.cmp_branches), many.cmp_ties)

    def test_default_is_independent_of_species_spelling_and_side(self):
        from dataclasses import replace
        a, b = self.pair()
        for left, right in ((a, b), (b, a), (replace(a, species_id='z'), replace(b, species_id='a'))):
            result = duel(left, right, start_energy_a=20, start_energy_b=20, turn_cap=1)
            self.assertEqual(result.rating, 500)
            self.assertEqual(result.win_probability_a, 0.5)

    def test_fight_three_keeps_physical_branches_and_discloses_pairings(self):
        a, b = self.pair()
        before = copy.deepcopy((a, b))
        result = fight_three((a,) * 3, (b,) * 3, 0, 0, policy='greedy')
        self.assertEqual(result['rating'], 500)
        self.assertEqual(result['won'], 0.5)
        self.assertEqual(result['cmp_tie_handling'], 'expected_value')
        self.assertIsNone(result['cmp_seed'])
        self.assertTrue(result['cmp_pairings'])
        for pairing in result['cmp_pairings']:
            self.assertEqual(pairing['species'], ['left', 'right'])
            self.assertIn('slots', pairing)
            self.assertTrue(pairing['ties'])
            self.assertEqual(set(pairing['ties'][0]) & {'a_first', 'b_first'}, {'a_first', 'b_first'})
        self.assertEqual(sum(row['probability'] for row in result['cmp_outcomes']), 1)
        self.assertEqual(result['rating'], sum(row['probability'] * row['result']['rating']
                                              for row in result['cmp_outcomes']))
        self.assertEqual((a, b), before)

    def test_explicit_seed_override_is_forwarded_and_disclosed(self):
        a, b = self.pair()
        for seed in (0, 1):
            result = fight_three((a,) * 3, (b,) * 3, 0, 0, policy='greedy', cmp_seed=seed)
            self.assertEqual(result, fight_three((a,) * 3, (b,) * 3, 0, 0,
                                                policy='greedy', cmp_seed=seed))
            self.assertEqual(result['cmp_tie_handling'], 'seeded_single_branch')
            self.assertEqual(result['cmp_seed'], seed)
            self.assertTrue(result['cmp_pairings'])
            self.assertTrue(all(pair['sampled_winners'] for pair in result['cmp_pairings']))

    def test_exhaustive_worker_counts_fractional_wins(self):
        a, b = self.pair()
        _init_worker((b,), ((0, 0),))
        row, = _score_loadout(('mirror', a))
        self.assertEqual(row[2:5], (500, 0.5, 1))
        from countercurrent.exhaustive_search import Loadout
        from countercurrent.laic_walrein_movesets import _throw_tally
        def member(name, fighter):
            return Loadout(name, name, 1, name, 'FAST', ('CHARGE',), (), (),
                           False, False, 1, (0, 0, 0), 100, 1, fighter)
        left, right = member('left', a), member('right', b)
        tally = _throw_tally((left,), [{'members': (right,) * 3}])
        self.assertEqual(tally['totals']['left']['CHARGE'], 13.5)
        self.assertEqual([tally['by_shield']['left'][s]['CHARGE'] for s in (0, 1, 2)],
                         [1.5, 4.5, 7.5])

    def test_sampled_branch_cache_is_rejected_without_losing_rows(self):
        cup = load_cup(Path(__file__).resolve().parents[1] / 'data/cups/open-great-league.json')
        with patch('countercurrent.exhaustive_search.CACHE_VERSION', 'exhaustive-duel-6'):
            old = _identity(cup, [], [])
        current = _identity(cup, [], [])
        self.assertNotEqual(current, old)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'scores.sqlite'
            db = _open_cache(path, old)
            db.execute("INSERT INTO meta(k, v) VALUES ('regression', 'preserved')")
            db.commit()
            db.close()
            with self.assertRaisesRegex(ValueError, 'choose a new --output-dir'):
                _open_cache(path, current)
            db = _open_cache(path, old)
            self.assertEqual(db.execute("SELECT v FROM meta WHERE k='regression'").fetchone()[0], 'preserved')
            db.close()

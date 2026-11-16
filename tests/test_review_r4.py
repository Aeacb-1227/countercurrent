import unittest

from research_engine.battle_state_core import Move
from countercurrent.shield_duel import duel, make_fighter


class CMPTieTests(unittest.TestCase):
    def fighters(self, first='a', second='b'):
        fast = Move('FAST', 'normal', 1, energy_gain=1, turns=1)
        charge = Move('KO', 'normal', 200, energy_cost=20, turns=1)
        return tuple(make_fighter(name, ('normal',), 100, 100, 80, False,
                                  fast, (charge,)) for name in (first, second))

    def test_caller_seeds_cover_both_cmp_orders_and_record_winners(self):
        a, b = self.fighters()
        outcomes = []
        for seed in (0, 1):
            result = duel(a, b, start_energy_a=20, start_energy_b=20,
                          turn_cap=1, cmp_seed=seed)
            repeat = duel(a, b, start_energy_a=20, start_energy_b=20,
                          turn_cap=1, cmp_seed=seed)
            self.assertEqual(result, repeat)
            self.assertEqual(result.cmp_seed, seed)
            self.assertEqual(result.cmp_tie_winners, (result.winner,))
            self.assertEqual(result.cmp_ties, 1)
            outcomes.append(result.winner)
        self.assertEqual(set(outcomes), {'a', 'b'})

    def test_explicit_pair_seed_depends_on_pair_and_is_disclosed(self):
        seeds = set()
        winners = set()
        for index in range(20):
            a, b = self.fighters(f'a{index}', 'b')
            result = duel(a, b, start_energy_a=20, start_energy_b=20, turn_cap=1,
                          cmp_seed=repr((a.species_id, b.species_id)))
            seeds.add(result.cmp_seed)
            winners.add(result.winner)
        self.assertEqual(len(seeds), 20)
        self.assertEqual(winners, {'a', 'b'})

    def test_explicit_pair_sampling_does_not_always_give_side_b_cmp(self):
        winners = set()
        for index in range(20):
            a, b = self.fighters(f'a{index}', 'b')
            result = duel(a, b, start_energy_a=20, start_energy_b=20, turn_cap=1,
                          cmp_seed=repr((a.species_id, b.species_id)))
            winners.add(result.winner)
        self.assertEqual(winners, {'a', 'b'})

    def test_one_sided_charge_does_not_record_a_cmp_tie(self):
        a, b = self.fighters()
        result = duel(a, b, start_energy_a=20, turn_cap=1)
        self.assertEqual(result.cmp_ties, 0)
        self.assertEqual(result.cmp_tie_winners, ())

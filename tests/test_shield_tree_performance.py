"""Exact replay equivalence and closed-form catch regression."""
import unittest
from dataclasses import replace
from research_engine.ordinary_team_battle import run_battle
from research_engine.shield_tree import ShieldTreeConfig, ShieldTree, _Prompt
from research_engine.test_shield_tree import side, CHIP
from countercurrent.experiments import POLICIES
from tests.shield_tree_samples import Samples


class ShieldTreePerformanceTests(unittest.TestCase):
    def test_closed_forms_retain_legal_catches_and_fixed_stay(self):
        for hp, moves in ((1, (CHIP,)), (80, (CHIP,))):
            tree = ShieldTree(None, ShieldTreeConfig(max_depth=1))
            a, b = side('a', moves=moves), side('b', (hp, 80, 80))
            calls = []
            def evaluate(prefix, depth, checkpoint=None):
                calls.append(prefix[-1][1:])
                return (1, 1, 1, 0) if prefix[-1][2] == 1 else (-1, -1, 0, 1)
            tree.evaluate = evaluate
            _, shield, catch = tree.decide(a, b, CHIP, 'a', 0, None, (1, 2))
            self.assertEqual((shield, catch), (False, 1))
            self.assertEqual(set(calls), {(False, None), (False, 1), (False, 2)})

    def test_catalog_resume_bit_identical_30_at_depths_2_and_4(self):
        from concurrent.futures import ProcessPoolExecutor
        with ProcessPoolExecutor(max_workers=8) as pool:
            rows = list(pool.map(compare_fixture, range(30)))
        self.assertEqual([row[0] for row in rows], list(range(30)))
        print('RESUME_EQUIVALENCE 30 fixtures x depths 2/4: full records identical', flush=True)


def compare_fixture(index):
    samples = Samples()
    a, b, _ = samples.pair(index)
    for depth in (2, 4):
        kwargs = dict(max_turns=900, chance_seed=0, fresh_battle=True,
                      shield_tree_config=ShieldTreeConfig(max_depth=depth))
        old = run_battle(a, b, POLICIES['shield_tree_bank'], POLICIES['shield_tree_bank'],
                         _shield_tree_resume=False, **kwargs)
        new = run_battle(a, b, POLICIES['shield_tree_bank'], POLICIES['shield_tree_bank'],
                         _shield_tree_resume=True, **kwargs)
        if old != new:
            raise AssertionError(f'full record mismatch at fixture {index}, depth {depth}')
    return index, True

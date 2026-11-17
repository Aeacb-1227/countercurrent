"""A seeded shield error is valued with the same side-specific thrower model."""
import unittest
from unittest.mock import patch

from research_engine import shield_tree
from research_engine.shield_tree import ShieldTree, ShieldTreeConfig, _Prompt
from research_engine.test_shield_tree import side, CHIP


class MistakeThrowerModelTests(unittest.TestCase):
    def test_mistaken_commitment_uses_resolved_thrower_model(self):
        # Defender A faces a closed-form chip (case 1: call). A certain error
        # flips it to a shield, which must be valued under B's thrower model.
        tree = ShieldTree(None, ShieldTreeConfig(max_depth=2, thrower_model_b='bait_heavy',
                                                 shield_error_rate_a=1.0))
        tree.evaluate = lambda prefix, depth, checkpoint=None: (0, 0, .5, .5)
        actor, defender = side('b', moves=(CHIP,)), side('a')
        self.assertEqual(shield_tree.closed_form(actor, defender), (False, 'case1'))
        seen = []
        real = shield_tree.throw_weights

        def spy(actor, defender, config):
            seen.append(config.thrower_model)
            return real(actor, defender, config)
        with patch.object(shield_tree, 'throw_weights', spy):
            (shield, catch), _ = tree.solve(_Prompt(actor, defender, 'a', None, (), 0), 0)
        self.assertEqual((shield, catch), (True, None))
        self.assertTrue(seen)
        self.assertEqual(set(seen), {'bait_heavy'})


if __name__ == '__main__':
    unittest.main()

"""Unused observable views must not be built inside every rollout turn."""
from dataclasses import replace
import unittest
from unittest.mock import patch

from research_engine import ordinary_team_battle as engine
from research_engine.shield_tree import ShieldTreeConfig
from research_engine.test_shield_tree import side, STAY


class LazyPolicyViewTests(unittest.TestCase):
    def test_no_decision_only_validates_initial_views(self):
        policy = replace(STAY, charge='charge_lookahead', replacement='typed_pressure')
        with patch.object(engine, '_policy_view', wraps=engine._policy_view) as views:
            result = engine.run_battle(side('a', energy=0), side('b', energy=0),
                                      policy, policy, chance_seed=0, max_turns=1,
                                      shield_tree_config=ShieldTreeConfig(max_depth=1))
        self.assertEqual((result.turns, result.reason), (1, 'turn_cap'))
        # One per side retains early configuration validation. Neither actor
        # faints, can afford a charge, or considers a voluntary switch.
        self.assertEqual(views.call_count, 2)


if __name__ == '__main__':
    unittest.main()

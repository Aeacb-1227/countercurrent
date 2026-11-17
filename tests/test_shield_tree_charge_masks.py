"""A frozen move-use commitment constrains lookahead unless inputs may misfire."""
from dataclasses import replace
import unittest
from unittest.mock import patch
from research_engine import shield_tree
from research_engine.execution_inputs import ExecutionProfile
from research_engine.ordinary_team_battle import run_battle
from research_engine.test_shield_tree import side, STAY, NUKE


class ShieldTreeChargeMaskTests(unittest.TestCase):
    def throws(self, profile=None):
        a=replace(side('a'),switch_clock=90)
        b=replace(side('b',moves=(NUKE,)),switch_clock=90)
        observed=[]
        original=shield_tree.throw_weights
        def weights(actor, defender, config):
            moves=original(actor,defender,config)
            observed.append(tuple(move.move_id for move,_ in moves))
            return moves
        with patch.object(shield_tree,'throw_weights',side_effect=weights):
            run_battle(a,b,STAY,STAY,max_turns=1,chance_seed=0,
                       charge_allowlists_a=(('NUKE',),)*3,execution_a=profile,
                       shield_tree_config=shield_tree.ShieldTreeConfig(max_depth=1))
        return observed[0]

    def test_tree_never_branches_an_ignored_charge_with_perfect_buttons(self):
        self.assertEqual(self.throws(),('NUKE',))

    def test_wrong_button_sensitivity_still_branches_all_affordable_equipment(self):
        self.assertEqual(set(self.throws(ExecutionProfile(wrong_charge_probability=1))),{'CHIP','NUKE'})

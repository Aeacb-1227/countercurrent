"""Owner-confirmed damage-only shield and Disguise regressions."""
import unittest
from dataclasses import replace

from countercurrent.catalog import Catalog
from research_engine.battle_state_core import Combatant, Move
from research_engine.ordinary_team_battle import Member, SideState, _charge
from research_engine.scenario_policy_battery import Policy
from research_engine.special_mechanics_state import MimikyuState


class DamageOnlyProtectionTests(unittest.TestCase):
    def hit(self, move_id, *, shield=False, disguise=False):
        move = Move.from_gm(Catalog.pinned().moves[move_id])
        fast = Move('TEST_FAST', 'normal', 1, energy_gain=1)
        def side(prefix):
            return SideState(tuple(Member(Combatant(prefix + str(i), ('normal',),
                100, 100, 500, 500, energy=100), fast, (move,)) for i in range(3)),
                shields=int(shield))
        actor, target = side('a'), side('b')
        if disguise:
            target = target.replace_member(replace(target.current, special_state=MimikyuState()))
        policy = Policy('outcome_tree', 'cheap', 'throw_ready', 'stay', False, 'a')
        _, result, _ = _charge(actor, target, move, policy, policy, None, forced_shield=shield)
        self.assertEqual(500 - result.current.combatant.hp, 1)
        self.assertEqual(result.shields, 0)
        if disguise:
            self.assertTrue(result.current.special_state.busted)
        return move, result.current.combatant

    def test_icy_wind_through_protect_shield(self):
        move, target = self.hit('ICY_WIND', shield=True)
        self.assertEqual(move.buffs, (-1, 0))
        self.assertEqual((target.attack_stage, target.defense_stage), (-1, 0))

    def test_icy_wind_through_intact_disguise(self):
        _, target = self.hit('ICY_WIND', disguise=True)
        self.assertEqual((target.attack_stage, target.defense_stage), (-1, -1))

    def test_acid_spray_through_intact_disguise(self):
        _, target = self.hit('ACID_SPRAY', disguise=True)
        self.assertEqual((target.attack_stage, target.defense_stage), (0, -3))

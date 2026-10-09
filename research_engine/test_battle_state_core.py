import math
import unittest

from battle_state_core import (
    CmpTieRequired, Combatant, DEEP_RESISTED, Move, PVP_BONUS, RESISTED, SHADOW_ATTACK,
    STAB, SUPER_EFFECTIVE, SWITCH_CLOCK_TURNS, apply_move_effect, cmp_order, ordinary_damage,
    resolve_charged_exchange, resolve_charged_move, resolve_simultaneous_fast_moves,
    stage_multiplier, type_effectiveness, voluntary_swap,
)


def mon(name="a", atk=120, defense=120, hp=120, energy=100, shields=1, types=("normal",), shadow=False):
    return Combatant(name, tuple(types), atk, defense, hp, hp, energy, shields, shadow=shadow)


class BattleStateCoreTests(unittest.TestCase):
    def test_stage_multipliers_current_formula(self):
        self.assertEqual(stage_multiplier(0),1.0)
        self.assertEqual(stage_multiplier(4),2.0)
        self.assertEqual(stage_multiplier(-4),0.5)
        self.assertAlmostEqual(stage_multiplier(2),1.5)
        self.assertAlmostEqual(stage_multiplier(-2),4/6)

    def test_type_effectiveness_including_immunity_step(self):
        self.assertAlmostEqual(type_effectiveness("water",("fire",)),SUPER_EFFECTIVE)
        self.assertAlmostEqual(type_effectiveness("water",("grass",)),RESISTED)
        self.assertAlmostEqual(type_effectiveness("normal",("ghost",)),DEEP_RESISTED)
        self.assertAlmostEqual(type_effectiveness("water",("fire","rock")),SUPER_EFFECTIVE**2)

    def test_ordinary_damage_exact_floor_formula(self):
        a=mon(types=("water",)); b=mon(types=("fire",))
        m=Move("W", "water", 50, energy_cost=35)
        expected=math.floor(50*STAB*(120/120)*SUPER_EFFECTIVE*1*1*0.5*PVP_BONUS)+1
        self.assertEqual(ordinary_damage(a,b,m),expected)

    def test_shadow_changes_damage_not_cmp_attack(self):
        a=mon(atk=100,types=("normal",),shadow=True); b=mon(atk=105,types=("normal",))
        m=Move("H","normal",50,energy_cost=35)
        self.assertGreater(a.damage_attack,a.attack)
        self.assertEqual(cmp_order(a,b),("b","a"))
        self.assertGreater(ordinary_damage(a,b,m),0)

    def test_shield_reduces_damage_to_one_but_effect_still_applies(self):
        a=mon(energy=100); b=mon(shields=1)
        m=Move("DEBUFF","normal",100,energy_cost=40,buff_apply_chance=1,buff_target="opponent",buffs=(0,-1))
        r=resolve_charged_move(a,b,m,shield=True)
        self.assertEqual(r.damage,1)
        self.assertEqual(r.defender.hp,b.max_hp-1)
        self.assertEqual(r.defender.shields,0)
        self.assertEqual(r.defender.defense_stage,-1)

    def test_chance_effect_requires_explicit_branch(self):
        a=mon(); b=mon()
        m=Move("RNG","normal",50,energy_cost=35,buff_apply_chance=.5,buff_target="self",buffs=(1,0))
        with self.assertRaises(ValueError): resolve_charged_move(a,b,m)
        yes=resolve_charged_move(a,b,m,effect_applies=True)
        no=resolve_charged_move(a,b,m,effect_applies=False)
        self.assertEqual(yes.attacker.attack_stage,1)
        self.assertEqual(no.attacker.attack_stage,0)

    def test_simultaneous_fast_moves_both_land_and_gain_energy(self):
        a=Combatant("a",("normal",),100,100,10,1,0,0)
        b=Combatant("b",("normal",),100,100,10,1,0,0)
        m=Move("F","normal",20,energy_gain=8,turns=1)
        r=resolve_simultaneous_fast_moves(a,m,b,m)
        self.assertTrue(r.a.fainted and r.b.fainted)
        self.assertEqual(r.a.energy,8)
        self.assertEqual(r.b.energy,8)

    def test_cmp_uses_underlying_attack_and_tie_is_explicit_branch(self):
        a=mon(atk=100); b=mon(atk=100)
        with self.assertRaises(CmpTieRequired): cmp_order(a,b)
        self.assertEqual(cmp_order(a,b,tie_breaker="a"),("a","b"))

    def test_first_cmp_ko_prevents_second_charge(self):
        a=Combatant("a",("normal",),130,80,50,50,100,0)
        b=Combatant("b",("normal",),120,80,10,10,100,0)
        nuke=Move("N","normal",200,energy_cost=40)
        r=resolve_charged_exchange(a,nuke,b,nuke)
        self.assertEqual(r.order,("a",))
        self.assertTrue(r.b.fainted)
        self.assertEqual(r.second_damage,0)

    def test_voluntary_swap_cost_and_post_charge_exception(self):
        a=mon()
        x,cost=voluntary_swap(a)
        self.assertEqual(cost,1)
        self.assertEqual(x.switch_cooldown_turns,SWITCH_CLOCK_TURNS)
        b=mon()
        y,cost2=voluntary_swap(b,post_charged_queued=True)
        self.assertEqual(cost2,0)
        self.assertEqual(y.switch_cooldown_turns,SWITCH_CLOCK_TURNS)


if __name__=="__main__": unittest.main()
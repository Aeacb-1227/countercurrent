"""Narrow 2026 turn-order invariants, not a certified 3v3 parity suite.

Official reference: https://pokemongo.com/news/pvp-updates2026
Additional footage-linked independent assessment:
https://github.com/mglerner/gopvpsim/blob/main/docs/validations/2026-09-03_new_turn_system_ground_truth.md

These tests exercise only explicitly defined, observable turn-boundary cases.
They do not certify charged-input latency, leaks/sneaks across every fast length,
or complete zero-cost post-charge swap behavior across arbitrary pending fast actions.
"""
import unittest
from dataclasses import replace

from battle_state_core import Combatant, Move, ordinary_damage, resolve_simultaneous_fast_moves
from ordinary_team_battle import Member, SideState, run_battle
from scenario_policy_battery import Policy


STAY=Policy("outcome_tree","cheap","throw_ready","stay",False,"a")
SWAP_FIRST=replace(STAY,switch="swap_first")
ONE_TURN=Move("FAST_1","normal",40,energy_gain=1,turns=1)
LONG_FAST=Move("FAST_4","normal",1,energy_gain=1,turns=4)
DEFENSE_DROP=Move("DEFENSE_DROP","normal",10,energy_cost=40,
                  buffs=(0,-2),buff_target="self",buff_apply_chance=1.0)
PLACEHOLDER=Move("PLACEHOLDER","normal",25,energy_cost=50)


def make_side(prefix, *, hp=100, attack=100, defense=100, energy=0,
              shields=0, fast=LONG_FAST, charge=PLACEHOLDER):
    return SideState(tuple(
        Member(Combatant(prefix+str(i),("normal",),attack,defense,hp,hp,
                         energy=energy if i==0 else 0),fast,(charge,))
        for i in range(3)
    ),shields=shields)


class NewTurnOrderingEvidenceTests(unittest.TestCase):
    def test_mutual_one_turn_lethal_fast_attacks_both_land_and_credit_energy(self):
        attacker=Combatant("a",("normal",),130,100,20,20)
        defender=Combatant("b",("normal",),100,100,20,20)
        a_move=Move("A_FAST","normal",30,energy_gain=4,turns=1)
        b_move=Move("B_FAST","normal",30,energy_gain=5,turns=1)
        result=resolve_simultaneous_fast_moves(attacker,a_move,defender,b_move)
        self.assertEqual((result.a.hp,result.b.hp),(0,0))
        self.assertEqual((result.a.energy,result.b.energy),(4,5))
        self.assertEqual((result.damage_to_a,result.damage_to_b),
                         (ordinary_damage(defender,attacker,b_move),
                          ordinary_damage(attacker,defender,a_move)))

    def test_charged_self_debuff_precedes_same_turn_lethal_fast(self):
        # Independent public 2026 ordering discriminator: normal fast power 40,
        # Attack 200 / Defense 100 -> 63 damage; -2 Defense -> 94 damage.
        # A delay of the debuff until AFTER the fast would leave the attacker
        # alive on 31 HP. The new priority order should faint it instead.
        a=make_side("a",hp=94,attack=150,defense=100,energy=40,
                    fast=LONG_FAST,charge=DEFENSE_DROP)
        b=make_side("b",hp=500,attack=200,defense=100,fast=ONE_TURN)
        b=replace(b,pending_fast=1)
        self.assertEqual(ordinary_damage(b.current.combatant,a.current.combatant,
                                         ONE_TURN),63)
        from ordinary_team_battle import _charge, _fast_completions
        # Inspect the transient post-charge stage BEFORE the forced switch.
        # The stage correctly resets on the fainted Pokémon's eventual exit.
        after_charge_a,after_charge_b,event=_charge(
            a,b,DEFENSE_DROP,STAY,STAY,None, forced_shield=False)
        self.assertEqual(after_charge_a.current.combatant.defense_stage,-2)
        self.assertEqual(ordinary_damage(after_charge_b.current.combatant,
                                         after_charge_a.current.combatant,
                                         ONE_TURN),94)
        after_fast_a,after_fast_b=_fast_completions(
            after_charge_a,after_charge_b)
        self.assertEqual(after_fast_a.current.combatant.hp,0)
        self.assertEqual(after_fast_b.current.combatant.energy,1)

        record=run_battle(a,b,STAY,STAY,max_turns=1)
        self.assertEqual(record.a.members[0].combatant.hp,0)
        self.assertEqual(record.a.members[0].combatant.defense_stage,0)
        self.assertEqual(record.b.current.combatant.energy,1)
        self.assertTrue(any("charge:DEFENSE_DROP" in e for e in record.events))
        self.assertEqual(record.reason,"turn_cap")

    def test_normal_quick_swap_precedes_completing_opponent_fast_damage(self):
        a=make_side("a",hp=100)
        b=replace(make_side("b",hp=100,attack=200,fast=ONE_TURN),
                  pending_fast=1)
        record=run_battle(a,b,SWAP_FIRST,STAY,max_turns=1)
        self.assertEqual(record.a.members[0].combatant.hp,100)
        self.assertLess(record.a.members[1].combatant.hp,100)
        self.assertEqual(record.a.active,1)
        self.assertEqual(record.a.switch_clock,89)
        self.assertEqual(record.turns,1)

    def test_forced_replacement_does_not_advance_turn(self):
        a=make_side("a")
        fainted=replace(a.current.combatant,hp=0)
        a=a.replace_current(fainted)
        b=make_side("b")
        record=run_battle(a,b,STAY,STAY,max_turns=0)
        self.assertEqual(record.turns,0)
        self.assertEqual(record.a.active,1)
        self.assertEqual(record.a.switch_clock,0)

    def test_apparent_battle_winner_remains_unvalidated_for_rankings(self):
        a=make_side("a",hp=50,attack=250,fast=ONE_TURN)
        b=make_side("b",hp=50,attack=50,fast=ONE_TURN)
        record=run_battle(a,b,STAY,STAY,max_turns=300)
        self.assertEqual(record.reason,"faint")
        self.assertIn(record.winner,("a","b",None))
        self.assertEqual(record.mechanics_parity_status,
                         "experimental_not_independently_replay_validated")
        self.assertFalse(record.eligible_for_strategic_ranking)


if __name__=="__main__":
    unittest.main()

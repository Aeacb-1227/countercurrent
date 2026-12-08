"""Synthetic information-boundary checks, not observed human policy evidence."""
from dataclasses import replace
import unittest
from unittest.mock import patch

from battle_state_core import Combatant, Move, SpecialMechanicRequired
from observable_policy import choose_matchup_replacement, choose_matchup_switch
from ordinary_team_battle import Member, SideState, _policy_view, _voluntary_target, run_battle
from scenario_policy_battery import Policy

FAST = Move('TAP', 'normal', 5, energy_gain=1, turns=2)
CHARGE = Move('THROW', 'normal', 1, energy_cost=100)
BASE = Policy('preserve', 'cheap', 'throw_ready', 'stay', False, 'a')
REACTIVE = replace(BASE, charge='typed_pressure', switch='revealed_matchup', replacement='revealed_matchup')


def member(name, kind='normal', fast=FAST):
    return Member(Combatant(name, (kind,), 100, 100, 1000, 1000), fast, (CHARGE,))


def sides():
    a = SideState((member('grass', 'grass'), member('fire', 'fire'), member('normal')))
    b = SideState((member('enemy', fast=replace(FAST, move_type='fire')), member('hidden'), member('hidden2')))
    return a, b


class RevealedMatchupTests(unittest.TestCase):
    def test_no_switch_until_completed_fast_reveals_type(self):
        a, b = sides()
        views = []
        def choose(view):
            views.append(view)
            return choose_matchup_switch(view)
        with patch('ordinary_team_battle.choose_matchup_switch', side_effect=choose):
            record = run_battle(a, b, REACTIVE, BASE, max_turns=3)
        self.assertIsNone(views[0].opponent_fast_type)
        self.assertEqual(views[-1].opponent_fast_type, 'fire')
        self.assertIn('a:swap:1', record.events)
        self.assertFalse(record.oracle_assumptions)
        self.assertFalse(record.eligible_for_strategic_ranking)
        self.assertNotIn('a:swap:1', run_battle(a, b, REACTIVE, BASE, max_turns=2).events)

    def test_hidden_fast_charge_energy_and_bench_do_not_change_initial_choice(self):
        a, b = sides()
        other = replace(b, members=(replace(b.current, fast=replace(FAST, move_type='water'),
            charged=(Move('SECRET', 'water', 99, energy_cost=50),),
            combatant=replace(b.current.combatant, energy=49)), member('secret1','dragon'), member('secret2','ice')))
        self.assertEqual(_policy_view(a,b), _policy_view(a,other))
        self.assertIsNone(choose_matchup_switch(_policy_view(a,b)))
        for enemy in (b,other):
            self.assertFalse(any(':swap:' in x for x in run_battle(a,enemy,REACTIVE,BASE,max_turns=1).events))

    def test_revealed_type_changes_choice_and_cooldown_blocks_switch(self):
        a,b=sides()
        view=_policy_view(a,b,'fire')
        self.assertEqual(choose_matchup_switch(view),1)
        self.assertIsNone(choose_matchup_switch(replace(view,opponent_fast_type='water')))
        self.assertIsNone(_voluntary_target(replace(a,switch_clock=1),b,REACTIVE,BASE,5,view))
        self.assertEqual(_voluntary_target(a,b,REACTIVE,BASE,5,view),1)
        self.assertIsNone(choose_matchup_switch(replace(view,active=1)))

    def test_fainted_reserves_and_double_ko_keep_information_boundary(self):
        a,b=sides()
        a=a.replace_current(replace(a.current.combatant,hp=0))
        v=_policy_view(a,b,'fire')
        self.assertEqual(choose_matchup_replacement(v),1)
        dead=replace(v.own[1],hp=0)
        self.assertEqual(choose_matchup_replacement(replace(v,own=(v.own[0],dead,v.own[2]))),2)
        b=b.replace_current(replace(b.current.combatant,hp=0))
        self.assertIsNone(_policy_view(a,b,'fire').opponent_fast_type)
        r=run_battle(a,b,REACTIVE,REACTIVE,max_turns=0)
        self.assertEqual((r.a.active,r.b.active),(1,1))

    def test_observations_persist_for_returning_opponent_but_do_not_transfer(self):
        a,b=sides()
        captured=[]
        def target(side,other,policy,other_policy,turns,view=None,other_charge_allowlists=None,*,forecast=None,
                   counterplay_plan=None):
            self.assertIsNone(other_charge_allowlists)
            if side.current.combatant.species_id.startswith('enemy') or side.current.combatant.species_id=='hidden':
                if turns==4:return 1
                if turns==95:return 0
                return None
            captured.append((turns,view.opponent_fast_type))
            return None
        with patch('ordinary_team_battle._voluntary_target',side_effect=target):
            run_battle(a,b,REACTIVE,BASE,max_turns=97)
        self.assertIn((4,'fire'),captured)  # pre-switch snapshot
        self.assertIn((6,None),captured)   # new opponent had not completed a move yet
        self.assertIn((96,'fire'),captured) # remembered on return, before its new hit

    def test_post_charge_switch_uses_public_snapshot_and_costs_no_extra_turn(self):
        a,b=sides()
        # Both complete one fast on turn 2, then both have a ready charge.
        cheap=Move('CHEAP','normal',1,energy_cost=1)
        a=a.replace_member(replace(a.current,charged=(cheap,)))
        b=b.replace_member(replace(b.current,charged=(cheap,)))
        r=run_battle(a,b,REACTIVE,BASE,max_turns=3)
        self.assertIn('a:post_charge_swap:1:turn=3',r.events)
        self.assertEqual(r.turns,3)
        self.assertEqual(r.a.switch_clock,90)
        self.assertFalse(r.oracle_assumptions)

    def test_ambiguous_duplicate_visible_identity_is_not_resolved_by_hidden_slot(self):
        a,b=sides()
        b=replace(b,members=(b.members[0],b.members[0],b.members[2]))
        with self.assertRaisesRegex(SpecialMechanicRequired,'distinct visible species'):
            run_battle(a,b,REACTIVE,BASE)

    def test_charged_ko_does_not_reveal_suppressed_fast(self):
        a,b=sides()
        a=a.replace_member(replace(a.current,combatant=replace(a.current.combatant,energy=100),
            charged=(Move('KO','normal',10000,energy_cost=100),)))
        b=replace(b,pending_fast=1)
        views=[]
        with patch('ordinary_team_battle.choose_matchup_switch',side_effect=lambda v: views.append(v)):
            r=run_battle(a,b,REACTIVE,BASE,max_turns=2)
        self.assertTrue(any('forced_swap' in e for e in r.events))
        self.assertTrue(all(v.opponent_fast_type is None for v in views))


if __name__=='__main__':unittest.main()


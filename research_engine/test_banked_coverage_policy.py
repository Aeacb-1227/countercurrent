"""Fictional energy-planning invariants, not human or live-game calibration."""
from dataclasses import replace
import unittest
from battle_state_core import Combatant, Move
from observable_policy import choose_charge, choose_banked_charge
from ordinary_team_battle import Member, SideState, _charged_choice, _policy_view, run_battle
from scenario_policy_battery import Policy

FAST = Move('F', 'normal', 5, energy_gain=10, turns=2)
FIRE = Move('FIRE', 'fire', 80, energy_cost=40)
WATER = Move('WATER', 'water', 90, energy_cost=50)
BASE = Policy('preserve', 'cheap', 'throw_ready', 'stay', False, 'a')
BANK = replace(BASE, charge='bank_for_coverage')


def side(prefix, *, types=('normal',), energy=0, shields=0, charged=(FIRE, WATER), fast=FAST, attack=100):
    return SideState(tuple(Member(Combatant(prefix + str(i), types, attack, 100, 50, 50,
                                          energy=energy if i == 0 else 0), fast, charged) for i in range(3)), shields=shields)


class BankedCoveragePolicyTests(unittest.TestCase):
    def test_banks_for_better_reachable_unaffordable_coverage_then_throws_it(self):
        a, b = side('a', energy=40), side('b', types=('fire',))
        self.assertEqual(choose_charge(_policy_view(a, b)), FIRE)
        self.assertIsNone(choose_banked_charge(_policy_view(a, b)))
        charged = a.replace_current(replace(a.current.combatant, energy=50))
        self.assertEqual(choose_banked_charge(_policy_view(charged, b)), WATER)
        r = run_battle(a, b, BANK, BASE, max_turns=3, chance_seed=0)
        own_charges = [e for e in r.events if e.startswith('a:charge:')]
        self.assertTrue(own_charges)
        self.assertTrue(own_charges[0].startswith('a:charge:WATER:'))
        self.assertFalse(r.eligible_for_strategic_ranking)

    def test_public_shields_change_intent_without_unrevealed_shield_decisions(self):
        view = _policy_view(side('a', energy=40), side('b', types=('fire',)))
        self.assertIsNone(choose_banked_charge(view))
        self.assertEqual(choose_banked_charge(replace(view, opponent_shields=1)), FIRE)
        self.assertEqual(choose_banked_charge(replace(view, opponent_types=None)), FIRE)

    def test_target_reacts_to_new_public_typing(self):
        view = _policy_view(side('a', energy=40), side('b', types=('fire',)))
        self.assertIsNone(choose_banked_charge(view))
        self.assertEqual(choose_banked_charge(replace(view, opponent_types=('grass',))), FIRE)

    def test_unreachable_and_above_cap_targets_cannot_stall_spending(self):
        view = _policy_view(side('a', energy=40), side('b', types=('fire',)))
        hypothetical = replace(view.own[0], fast=replace(FAST, energy_gain=0))
        self.assertEqual(choose_banked_charge(replace(view, own=(hypothetical, *view.own[1:]))), FIRE)
        overcap = Move('OVER_CAP', 'water', 999, energy_cost=110)
        a = side('a', energy=40, charged=(FIRE, overcap))
        self.assertEqual(choose_banked_charge(_policy_view(a, side('b', types=('fire',)))), FIRE)

    def test_hidden_opponent_stats_loadout_energy_queue_and_bench_do_not_change_intent(self):
        a, b = side('a', energy=40), side('b', types=('fire',))
        secret = replace(b.current, combatant=replace(b.current.combatant, attack=500, hp=1, max_hp=200, energy=100),
                         fast=replace(FAST, move_type='grass'), charged=(Move('SECRET', 'grass', 200, energy_cost=30),))
        other = replace(b, members=(secret, side('hidden', types=('dragon',)).members[1], side('hidden', types=('ice',)).members[2]), pending_fast=9)
        self.assertEqual(_policy_view(a, b), _policy_view(a, other))
        self.assertIsNone(_charged_choice(a, BANK, _policy_view(a, b)))
        self.assertIsNone(_charged_choice(a, BANK, _policy_view(a, other)))

    def test_whole_team_winner_changes_when_premature_weak_spending_is_avoided(self):
        cheap, nuke = Move('CHEAP', 'normal', 1, energy_cost=30), Move('NUKE', 'normal', 100, energy_cost=60)
        a, b = side('a', charged=(cheap, nuke)), side('b', charged=(nuke,), attack=70)
        naive = run_battle(a, b, replace(BASE, charge='typed_pressure'), BASE, chance_seed=0)
        planned = run_battle(a, b, BANK, BASE, chance_seed=0)
        self.assertEqual((naive.winner, planned.winner), ('b', 'a'))
        self.assertEqual((naive.reason, planned.reason), ('faint', 'faint'))
        self.assertTrue(next(e for e in planned.events if e.startswith('a:charge:')).startswith('a:charge:NUKE:'))
        self.assertEqual(planned.oracle_assumptions, ())

    def test_move_use_commitment_hides_ignored_attacks_from_planning(self):
        a, b = side('a', energy=40), side('b', types=('fire',))
        allowed = (('FIRE',),) * 3
        self.assertEqual(_charged_choice(a, BANK, _policy_view(a, b, charge_allowlists=allowed), allowed[0]), FIRE)
        record = run_battle(a, b, BANK, BASE, chance_seed=0, max_turns=1, charge_allowlists_a=allowed)
        self.assertTrue(record.events[0].startswith('a:charge:FIRE:'))

    def test_banking_can_lose_a_race_where_immediate_affordable_damage_wins(self):
        a = side('a', energy=40)
        a = replace(a, members=tuple(replace(m, combatant=replace(m.combatant, hp=5, energy=40)) for m in a.members))
        b = side('b', types=('fire',), attack=300, fast=replace(FAST, turns=1))
        b = replace(b, members=tuple(replace(m, combatant=replace(m.combatant, hp=1)) for m in b.members))
        immediate = run_battle(a, b, replace(BASE, charge='typed_pressure'), BASE, chance_seed=0)
        banking = run_battle(a, b, BANK, BASE, chance_seed=0)
        self.assertEqual((immediate.winner, banking.winner), ('a', 'b'))
        self.assertEqual((immediate.reason, banking.reason), ('faint', 'faint'))

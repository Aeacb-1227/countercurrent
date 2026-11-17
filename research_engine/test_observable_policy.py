"""Fictional decision invariants, not observed play or mechanics parity."""
import unittest
from dataclasses import fields, replace

from battle_state_core import Combatant, Move, SpecialMechanicRequired
from observable_policy import PolicyView, choose_charge, choose_replacement
from ordinary_team_battle import Member, SideState, _policy_view, run_battle
from scenario_policy_battery import Policy
from special_mechanics_state import MorpekoState, AegislashState

FAST = Move("FAST", "normal", 5, energy_gain=10, turns=2)
FIRE = Move("FIRE", "fire", 80, energy_cost=40)
WATER = Move("WATER", "water", 90, energy_cost=50)
BASE = Policy("outcome_tree", "cheap", "throw_ready", "stay", False, "a")
ADAPT = replace(BASE, charge="typed_pressure", replacement="typed_pressure")


def member(name, kind="normal", *, hp=100, energy=100, fast=FAST):
    return Member(Combatant(name, (kind,), 100, 100, 100, hp, energy=energy),
                  fast, (FIRE, WATER))


def own():
    return SideState((member("lead"),
                      member("grass", fast=replace(FAST, move_type="grass")),
                      member("water", fast=replace(FAST, move_type="water"))))


def opponent(kind="fire", *, fainted=False):
    return SideState((member("visible", kind, hp=0 if fainted else 100),
                      member("hidden1"), member("hidden2")), shields=0)


class ObservablePolicyTests(unittest.TestCase):
    def test_schema_does_not_carry_hidden_opponent_state(self):
        self.assertEqual({f.name for f in fields(PolicyView)},
                         {"own", "active", "opponent_types", "opponent_shields", "opponent_fast_type", "opponent_disguise_intact", "public_opponent", "opponent_move_options", "opponent_combat_options", "own_shields", "own_switch_ready", "own_switch_remaining_ms", "opponent_revealed_combat_options"})

    def test_switch_time_is_only_our_own_clock(self):
        source = own()
        a = _policy_view(source, opponent())
        self.assertTrue(a.own_switch_ready)
        self.assertIsNone(a.own_switch_remaining_ms)
        locked = replace(source, switch_clock=23)
        locked_view = _policy_view(locked, opponent())
        self.assertFalse(locked_view.own_switch_ready)
        self.assertIsNone(locked_view.own_switch_remaining_ms)

    def test_charge_changes_with_visible_type_and_public_shields(self):
        # Fire is cheaper, but Water has greater typed power/energy vs Fire.
        fire = _policy_view(own(), opponent("fire"))
        self.assertEqual(choose_charge(fire), WATER)
        self.assertEqual(choose_charge(replace(fire, opponent_types=("grass",))), FIRE)
        self.assertEqual(choose_charge(replace(fire, opponent_shields=1)), FIRE)
        # No banked, unaffordable attack is conjured into the action set.
        poor = own().replace_current(replace(own().current.combatant, energy=39))
        self.assertIsNone(choose_charge(_policy_view(poor, opponent())))

    def test_hidden_stats_moves_energy_and_backline_do_not_change_view_or_decision(self):
        a, b = own(), opponent()
        visible = replace(b.current, combatant=replace(b.current.combatant,
                          attack=200, defense=50, hp=7, max_hp=200, energy=0),
                          charged=(Move("SECRET", "grass", 200, energy_cost=60),),
                          fast=replace(FAST, move_type="electric", energy_gain=1))
        changed = replace(b, members=(visible, member("unrevealed-dragon", "dragon"),
                                      member("unrevealed-ice", "ice")), pending_fast=4)
        v = _policy_view(a, b)
        self.assertEqual(v, _policy_view(a, changed))
        for enemy in (b, changed):
            record = run_battle(a, enemy, ADAPT, BASE, max_turns=1)
            self.assertTrue(record.events[0].startswith("a:charge:WATER:"))
            self.assertEqual(record.oracle_assumptions, ())
            self.assertFalse(record.eligible_for_strategic_ranking)

    def test_replacement_responds_to_visible_type_and_excludes_fainted_slots(self):
        a = own().replace_current(replace(own().current.combatant, hp=0))
        self.assertEqual(choose_replacement(_policy_view(a, opponent("fire"))), 2)
        self.assertEqual(choose_replacement(_policy_view(a, opponent("water"))), 1)
        members = list(a.members)
        members[2] = replace(members[2], combatant=replace(members[2].combatant, hp=0))
        self.assertEqual(choose_replacement(_policy_view(replace(a, members=tuple(members)), opponent())), 1)

    def test_forced_replacement_in_trajectory_has_no_turn_cost(self):
        a = own().replace_current(replace(own().current.combatant, hp=0))
        a = replace(a, switch_clock=17, pending_fast=2)
        r = run_battle(a, opponent(), ADAPT, BASE, max_turns=0)
        self.assertEqual((r.a.active, r.turns, r.a.switch_clock, r.a.pending_fast), (2, 0, 17, 0))
        self.assertIn("a:forced_swap:2:turn=0", r.events)
        self.assertEqual(run_battle(a, opponent(), BASE, BASE, max_turns=0).a.active, 1)

    def test_double_ko_choices_do_not_see_each_other(self):
        a = own().replace_current(replace(own().current.combatant, hp=0))
        # A reveals a grass member in slot 1. If B saw A's choice first,
        # B would select its fire slot 2, instead of the blind slot 1.
        b = SideState((member("dead", hp=0), member("water", "water", fast=replace(FAST, move_type="water")),
                       member("fire", "fire", fast=replace(FAST, move_type="fire"))))
        a = replace(a, members=(a.members[0], replace(a.members[1], combatant=replace(a.members[1].combatant, types=("grass",))), a.members[2]))
        r = run_battle(a, b, ADAPT, ADAPT, max_turns=0)
        self.assertEqual((r.a.active, r.b.active), (1, 1))
        self.assertIsNone(_policy_view(a, b).opponent_types)

    def test_supported_special_routes_resolve(self):
        a = own()
        a = a.replace_member(replace(a.current, special_state=MorpekoState()))
        self.assertEqual(run_battle(a, opponent(), ADAPT, BASE).reason, 'faint')

    def test_unreviewed_observable_special_route_still_fails(self):
        a = own().replace_member(replace(own().current, special_state=AegislashState()))
        with self.assertRaises(SpecialMechanicRequired):
            run_battle(a, opponent(), ADAPT, BASE)

    def test_full_teams_resolve_and_caps_remain_uncertain(self):
        r = run_battle(own(), opponent(), ADAPT, ADAPT, chance_seed=0)
        self.assertEqual(r.reason, "faint")
        self.assertTrue(any("forced_swap" in e for e in r.events))
        self.assertFalse(r.eligible_for_strategic_ranking)
        capped = run_battle(own(), opponent(), ADAPT, ADAPT, max_turns=1)
        self.assertEqual(capped.reason, "turn_cap")
        self.assertIsNone(capped.winner)

    def test_invalid_replacement_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "replacement"):
            replace(BASE, replacement="clairvoyant")


if __name__ == "__main__":
    unittest.main()

"""Multi-fast banking must pay for the complete publicly possible race."""
from dataclasses import replace
import json
import unittest
from unittest.mock import patch

from battle_state_core import Combatant, Move
from observable_policy import OwnMember, PolicyView
from public_battle_history import PublicHistory
from public_combat import PublicCombatOptions
from public_counterplay import PublicCounterplayContext, analyze_public_counterplay
from ordinary_team_battle import Member, SideState, _policy_view, run_battle
from scenario_policy_battery import Policy


FAST = Move("BUILD", "steel", 1, energy_gain=10, turns=2)
CHEAP = Move("CHIP", "steel", 10, energy_cost=30)
NUKE = Move("THREAT", "steel", 160, energy_cost=60)
FOE_FAST = Move("SLOW", "normal", 1, energy_gain=1, turns=5)
FOE_CHARGE = Move("REPLY", "normal", 1, energy_cost=100)


def fixture(*, own_hp=120, fast=FAST, foe_fast=FOE_FAST,
            foe_charge=FOE_CHARGE, foe_energy=0, foe_shields=0, remaining=1):
    attacker = Combatant("ours", ("steel",), 110, 130, 120, own_hp, energy=30)
    own = OwnMember(attacker.types, own_hp, 120, 30, fast,
                    (CHEAP, NUKE), combatant=attacker)
    reserves = tuple(replace(own, hp=0, energy=0,
                             combatant=replace(attacker, species_id=f"own{i}",
                                               hp=0, energy=0)) for i in (1, 2))
    history = PublicHistory(initial_energy_known_zero=True,
                            initial_stages_known_zero=True)
    history.observe_active("foe", ("normal",), (75, 76), remaining, 0)
    history.observe_fast(foe_fast.move_id, foe_fast.energy_gain, 0)
    public = history.snapshot(1)
    member = replace(public.members[0], energy_range=(foe_energy, foe_energy))
    public = replace(public, members=(member,), switch_remaining_range=(0, 0))
    options = PublicCombatOptions("foe", (100., 100.), (100., 100.),
                                  (100, 100), (foe_fast,), (foe_charge,))
    return PolicyView((own, *reserves), 0, ("normal",), foe_shields,
                      opponent_fast_type="normal", public_opponent=public,
                      opponent_combat_options=options)


class TimedBankingTests(unittest.TestCase):
    def test_three_fast_bank_is_visible_beyond_two_decision_horizon(self):
        plan = analyze_public_counterplay(fixture())
        self.assertEqual(plan.action, "fast")
        event = json.loads(plan.event())
        self.assertEqual(event["bank_target_move_id"], "THREAT")
        line = next(row for row in event["timed_banking_lines"]
                    if row["throw_move_id"] == "THREAT")
        self.assertEqual(line["fast_attacks"], 3)
        self.assertEqual(line["wait_turns"], 6)
        self.assertEqual(line["energy_on_arrival"], 60)
        self.assertTrue(line["selectable"])
        self.assertIsNotNone(line["called_utility"])
        self.assertIsNone(line["shielded_utility"])
        self.assertFalse(event["human_probabilities_used"])

    def test_full_race_rejects_wait_that_a_faster_enemy_can_punish(self):
        danger = replace(FOE_FAST, power=30, energy_gain=20, turns=1)
        nuke = replace(FOE_CHARGE, power=160, energy_cost=40)
        v = fixture(own_hp=40, fast=replace(FAST, turns=5),
                    foe_fast=danger, foe_charge=nuke)
        plan = analyze_public_counterplay(v)
        self.assertIsNone(plan.bank_target_move_id)
        self.assertTrue(plan.banking_lines)
        self.assertTrue(all(not row.selectable for row in plan.banking_lines))
        self.assertTrue(any(row.status == "cannot_exclude_knockout_during_bank"
                            for row in plan.banking_lines))

    def test_bait_at_earned_threat_energy_keeps_both_shield_and_call(self):
        plan = analyze_public_counterplay(fixture(foe_shields=1))
        bait = next(row for row in plan.banking_lines if row.throw_move_id == "CHIP")
        self.assertEqual(bait.target_move_id, "THREAT")
        self.assertEqual(bait.energy_on_arrival, 60)
        self.assertGreater(bait.target_damage_lower, bait.throw_damage_lower)
        self.assertIsNotNone(bait.called_utility)
        self.assertIsNotNone(bait.shielded_utility)
        self.assertEqual(bait.worst_utility,
                         min(bait.called_utility, bait.shielded_utility))

    def test_unmodeled_enemy_switch_cannot_authorize_an_optimistic_long_bank(self):
        plan = analyze_public_counterplay(fixture(remaining=3))
        self.assertIsNone(plan.bank_target_move_id)
        self.assertTrue(plan.banking_lines)
        self.assertTrue(all(not row.selectable for row in plan.banking_lines))
        self.assertTrue(all(row.status == "opponent_switch_or_replacement_unresolved"
                            for row in plan.banking_lines))

    def test_state_exhaustion_is_unknown_and_preserves_existing_plan(self):
        v = fixture()
        with patch("public_counterplay.MAX_BANK_FAST_ATTACKS", 0):
            before = analyze_public_counterplay(v)
        with patch("public_survival.MAX_STATES", 0):
            exhausted = analyze_public_counterplay(v)
        self.assertEqual((exhausted.action, exhausted.move),
                         (before.action, before.move))
        self.assertIsNone(exhausted.bank_target_move_id)
        self.assertTrue(all(not row.selectable for row in exhausted.banking_lines))
        self.assertTrue(any("state_limit" in row.status for row in exhausted.banking_lines))

    def test_bank_uses_equipped_move_mask_and_replans_after_each_fast(self):
        v = fixture()
        restricted = replace(v, own=(replace(v.own[0], charged=(CHEAP,)), *v.own[1:]))
        self.assertFalse(analyze_public_counterplay(restricted).banking_lines)
        plan = analyze_public_counterplay(v)
        self.assertEqual(plan.action, "fast")
        # An unexpected public attack changes the next decision; the planned
        # three-fast wait is never blindly committed as a macro.
        wounded = replace(v.own[0], hp=1, energy=40,
                           combatant=replace(v.own[0].combatant, hp=1, energy=40))
        next_plan = analyze_public_counterplay(replace(v, own=(wounded, *v.own[1:])))
        self.assertIsNone(next_plan.bank_target_move_id)

    def test_opposing_stage_effects_do_not_gain_an_unsupported_wait_projection(self):
        effect = replace(FOE_CHARGE, buff_apply_chance=1,
                         buffs=(-1, 0), buff_target="opponent")
        plan = analyze_public_counterplay(fixture(foe_charge=effect))
        self.assertIsNone(plan.bank_target_move_id)
        self.assertTrue(plan.banking_lines)
        self.assertTrue(all(row.status == "bank_stage_continuation_unknown"
                            for row in plan.banking_lines))

    def test_final_shield_commitment_is_fixed_across_unknown_enemy_moves(self):
        v = fixture(foe_shields=1, foe_energy=100,
                    foe_charge=replace(FOE_CHARGE, power=160, energy_cost=60))
        v = replace(v, own_shields=1, opponent_combat_options=replace(
            v.opponent_combat_options, attack_range=(130., 130.)))
        context = PublicCounterplayContext.from_view(v)
        pos = context.initial()
        called = context.enemy_replies(pos, "charged", CHEAP,
                                       opponent_shield_commitment=False)
        shielded = context.enemy_replies(pos, "charged", CHEAP,
                                         opponent_shield_commitment=True)
        self.assertTrue(called and shielded)
        self.assertTrue(all("foe_shield0" in label for label, _ in called))
        self.assertTrue(all("foe_shield1" in label for label, _ in shielded))
        def own_commitments(replies):
            return {label.split("own_shield", 1)[1][0] for label, _ in replies
                    if label.startswith("simultaneous_cmp_")}
        self.assertTrue(own_commitments(called))
        self.assertEqual(own_commitments(called), own_commitments(shielded))

    def test_ready_cheaper_knockout_is_not_displaced_by_a_longer_bank(self):
        v = fixture()
        lethal = replace(CHEAP, power=160)
        v = replace(v, own=(replace(v.own[0], charged=(lethal, NUKE)), *v.own[1:]))
        plan = analyze_public_counterplay(v)
        self.assertEqual((plan.action, plan.move), ("charge", lethal))
        self.assertIsNone(plan.bank_target_move_id)

    def test_fast_finish_and_energy_cap_do_not_create_fictional_banking_energy(self):
        v = fixture(fast=replace(FAST, power=100))
        plan = analyze_public_counterplay(v)
        self.assertTrue(plan.banking_lines)
        self.assertTrue(all(row.status == "fast_finish_before_charge_target"
                            for row in plan.banking_lines))
        capped = fixture()
        member = replace(capped.own[0], energy=95,
                         combatant=replace(capped.own[0].combatant, energy=95),
                         charged=(CHEAP, replace(NUKE, energy_cost=100)))
        lines = analyze_public_counterplay(replace(capped, own=(member, *capped.own[1:]))).banking_lines
        self.assertTrue(lines)
        self.assertTrue(all(row.energy_on_arrival == 100 for row in lines))

    def test_hidden_actual_stats_energy_and_queue_do_not_change_extended_plan(self):
        v = fixture()
        ours = SideState(tuple(Member(m.combatant, m.fast, m.charged) for m in v.own), shields=0)
        foe = Combatant("foe", ("normal",), 100, 100, 100, 76)
        members = tuple(Member(replace(foe, species_id="foe" if i == 0 else f"f{i}",
                                       hp=76 if i == 0 else 0), FOE_FAST,
                               (FOE_CHARGE,)) for i in range(3))
        original = SideState(members, shields=0)
        changed_member = replace(original.current, combatant=replace(
            original.current.combatant, attack=999, defense=999, max_hp=999,
            hp=1, energy=100), fast=replace(FOE_FAST, power=999),
            charged=(replace(FOE_CHARGE, power=999),))
        changed = replace(original.replace_member(changed_member), pending_fast=4)
        def decision(enemy):
            public_view = _policy_view(
                ours, enemy, "normal", public_opponent=v.public_opponent,
                public_combat={"foe": v.opponent_combat_options})
            return analyze_public_counterplay(public_view)
        self.assertIsNotNone(decision(original).bank_target_move_id)
        self.assertEqual(decision(original), decision(changed))

    def test_long_bank_reverses_a_native_last_survivor_loss(self):
        # Three-slot native state resumed in the endgame. Invented species
        # and moves make this a software fixture, never a ladder sample.
        v = fixture(own_hp=40, foe_fast=replace(FOE_FAST, power=20, turns=5))
        ours = SideState(tuple(Member(m.combatant, m.fast, m.charged) for m in v.own), shields=0)
        source = v.opponent_combat_options
        c = Combatant("foe", ("normal",), 100, 100, 100, 76)
        enemy = SideState(tuple(Member(
            replace(c, species_id="foe" if i == 0 else f"foe{i}", hp=76 if i == 0 else 0),
            source.fast[0], source.charged) for i in range(3)), shields=0)
        planner = Policy("outcome_tree", "counterplay", "throw_ready", "counterplay",
                         False, "a", "revealed_matchup")
        opponent = Policy("outcome_tree", "cheap", "throw_ready", "stay", False, "a")
        def run():
            return run_battle(ours, enemy, planner, opponent, max_turns=200,
                              public_combat={"foe": source})
        with patch("public_counterplay.MAX_BANK_FAST_ATTACKS", 0):
            original = run()
        extended = run()
        self.assertEqual((original.winner, extended.winner), ("b", "a"))
        self.assertTrue(any("bounded_timed_bank_last_opponent" in e for e in extended.events))
        self.assertTrue(any("a:charge:THREAT:" in e for e in extended.events))


if __name__ == "__main__":
    unittest.main()

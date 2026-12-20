import unittest
from dataclasses import replace

from battle_state_core import Combatant, Move, SpecialMechanicRequired
from ordinary_team_battle import Member, SideState, run_battle
from pinned_pvpoke_scalars import MEGA_BONUS
from scenario_policy_battery import Policy
from special_mechanics_state import AegislashFormStats, AegislashState, CramorantState, MimikyuState, MorpekoState


FAST = Move("F", "normal", 5, energy_gain=10, turns=2)
CHEAP = Move("C", "normal", 30, energy_cost=30)
NUKE = Move("N", "normal", 100, energy_cost=60)
STAY = Policy("preserve", "cheap", "throw_ready", "stay", False, "a")
PROTECT = replace(STAY, shield="protect")


def side(prefix, *, hp=50, attack=100, energy=0, shields=2, charged=(CHEAP, NUKE)):
    return SideState(tuple(
        Member(Combatant(prefix + str(i), ("normal",), attack, 100, hp, hp,
                         energy=energy if i == 0 else 0),
               FAST, charged)
        for i in range(3)
    ), shields=shields)


def _charge_turn_numbers(record):
    return [int(event.rsplit("turn=", 1)[1])
            for event in record.events if event.startswith("a:charge:")]


class TeamBattleTests(unittest.TestCase):
    def test_remaining_slots_preserve_order_for_each_faint_pattern(self):
        initial = side("remaining")
        for mask in range(8):
            living = tuple(i for i in range(3) if mask & (1 << i))
            members = tuple(member if i in living else
                            replace(member, combatant=replace(member.combatant, hp=0))
                            for i, member in enumerate(initial.members))
            for active in range(3):
                with self.subTest(living=living, active=active):
                    self.assertEqual(replace(initial, members=members, active=active).remaining, living)

    def test_charged_cooldown_is_the_same_for_one_and_two_turn_move_entries(self):
        # PvPoke a8c8179 Battle.js:377–379, 405–409, 548–550 fixes Charged
        # Attack timing for both fighters, regardless of move metadata.
        fast = Move("F", "normal", 0, energy_gain=1, turns=1)
        one = Move("ONE", "normal", 1, energy_cost=20, turns=1)
        two = Move("TWO", "normal", 1, energy_cost=20, turns=2)

        def battle(charged):
            def one_side(prefix):
                members = []
                for i in range(3):
                    hp = 400 if i == 0 else 0
                    members.append(Member(
                        Combatant(prefix + str(i), ("normal",), 100, 100, 400, hp,
                                  energy=40 if i == 0 else 0),
                        fast, (charged,)))
                return SideState(tuple(members), shields=0)
            return run_battle(one_side("a"), one_side("b"), STAY, STAY, max_turns=8)

        short = _charge_turn_numbers(battle(one))
        long = _charge_turn_numbers(battle(two))
        self.assertEqual(short, [1, 3])
        self.assertEqual(long, [1, 3])

    def test_lethal_shield_uses_the_resolved_charge_multipliers(self):
        lethal = replace(STAY, shield="lethal")
        attacker = side("a", energy=60, charged=(NUKE,))
        defender = side("b", hp=50, shields=1)
        for undercharge, expected_hp, expected_shields in ((False, 49, 0), (True, 10, 1)):
            with self.subTest(undercharge=undercharge):
                result = run_battle(attacker, defender, replace(STAY, undercharge=undercharge),
                                    lethal, max_turns=1, allow_oracle_policies=True)
                self.assertEqual(result.b.current.combatant.hp, expected_hp)
                self.assertEqual(result.b.shields, expected_shields)

        mega = replace(NUKE, move_id="MEGA", is_mega_move=True)
        attacker = attacker.replace_member(replace(
            attacker.current, charged=(CHEAP, mega),
            mega_third_enabled=True, mega_move_multiplier=MEGA_BONUS[-1],
        ))
        # The ordinary nuke deals 79 and the boosted one deals 102.
        result = run_battle(attacker, side("b", hp=85, shields=1),
                            replace(STAY, charge="expensive"), lethal,
                            max_turns=1, allow_oracle_policies=True)
        self.assertEqual(result.b.current.combatant.hp, 84)
        self.assertEqual(result.b.shields, 0)

    def test_final_ko_at_event_cap_keeps_the_battle_result(self):
        attacker = side("a", energy=60, charged=(NUKE,))
        defender = side("b", hp=30, shields=0)
        fainted_bench = tuple(
            replace(member, combatant=replace(member.combatant, hp=0))
            for member in defender.members[1:]
        )
        last_opponent = replace(defender, members=(defender.current, *fainted_bench))

        at_cap = run_battle(attacker, last_opponent, STAY, STAY, max_events=1)
        self.assertEqual((at_cap.winner, at_cap.reason, at_cap.turns), ("a", "faint", 1))
        self.assertEqual(at_cap, run_battle(attacker, last_opponent, STAY, STAY, max_events=2))

        reserves_alive = run_battle(attacker, defender, STAY, STAY, max_events=1)
        self.assertEqual((reserves_alive.winner, reserves_alive.reason), (None, "event_cap"))

    def test_full_three_member_battle_reaches_terminal(self):
        r = run_battle(side("a", hp=50, attack=150), side("b", hp=30), STAY, STAY)
        self.assertEqual(r.reason, "faint")
        self.assertIn(r.winner, ("a", "b"))
        self.assertTrue(r.turns > 0)
        self.assertEqual(len(r.a.members), 3)
        self.assertEqual(len(r.b.members), 3)

    def test_team_shields_are_shared_across_forced_replacements(self):
        a = side("a", hp=15, attack=100, energy=60, charged=(NUKE,))
        b = side("b", hp=15, attack=200, energy=60, charged=(NUKE,))
        r = run_battle(a, b, PROTECT, PROTECT)
        self.assertEqual(r.reason, "faint")
        self.assertLess(r.a.shields, 2)
        self.assertLess(r.b.shields, 2)
        self.assertGreaterEqual(r.a.shields, 0)
        self.assertGreaterEqual(r.b.shields, 0)

    def test_voluntary_swap_preserves_energy_and_resets_stages(self):
        s = side("a", energy=40)
        s = s.replace_current(replace(s.current.combatant, attack_stage=2))
        after = s.swap(1)
        self.assertEqual(after.members[0].combatant.energy, 40)
        self.assertEqual(after.members[0].combatant.attack_stage, 0)
        self.assertEqual(after.switch_clock, 90)
        with self.assertRaises(ValueError):
            after.swap(2)

    def test_catch_policy_switches_before_committed_charge(self):
        catch = replace(STAY, switch="catch")
        r = run_battle(side("a", hp=60), side("b", hp=60, energy=60),
                       catch, STAY, max_turns=5, allow_oracle_policies=True)
        self.assertTrue(any(e.startswith("a:catch_attempt:") for e in r.events))
        self.assertEqual(r.a.members[0].combatant.hp, 60)
        self.assertLess(r.a.members[1].combatant.hp, 60)
        self.assertEqual(r.oracle_assumptions,
                         ("a:catch_knows_opponent_throw_intent",))

    def test_nonoracle_swap_is_not_suppressed_by_opponents_charge(self):
        # Official swap-before-damage rule: the same declared first pivot is
        # chosen whether or not an unseen opposing throw is ready.
        pivot = replace(STAY, switch="swap_first")
        for swapping_side in ("a", "b"):
            with self.subTest(side=swapping_side):
                waiting, throwing = side("p", hp=500), side("t", hp=500, energy=60)
                if swapping_side == "a":
                    r = run_battle(waiting, throwing, pivot, STAY, max_turns=1)
                    swapped = r.a
                else:
                    r = run_battle(throwing, waiting, STAY, pivot, max_turns=1)
                    swapped = r.b
                self.assertEqual(swapped.active, 1)
                self.assertEqual(swapped.members[0].combatant.hp, 500)
                self.assertLess(swapped.members[1].combatant.hp, 500)
                self.assertEqual(swapped.members[1].combatant.energy, 0)
                self.assertEqual((swapped.switch_clock, swapped.pending_fast, r.turns), (89, 0, 1))
                self.assertEqual(r.oracle_assumptions, ())

    def test_charge_selection_does_not_anticipate_opposing_pivot(self):
        # At selection the visible lead is Grass, then a simultaneous pivot
        # reveals Water. Choose Fire against the lead, not the hidden arrival.
        fire = Move("FIRE", "fire", 80, energy_cost=40)
        water = Move("WATER", "water", 90, energy_cost=50)
        a = side("a", hp=500, energy=100, charged=(fire, water))
        b = side("b", hp=500, shields=0)
        members = list(b.members)
        members[0] = replace(members[0], combatant=replace(members[0].combatant, types=("grass",)))
        members[1] = replace(members[1], combatant=replace(members[1].combatant, types=("water",)))
        b = replace(b, members=tuple(members))
        r = run_battle(a, b, replace(STAY, charge="typed_pressure"),
                       replace(STAY, switch="swap_first"), max_turns=1)
        self.assertEqual(r.b.active, 1)
        self.assertTrue(any(e.startswith("a:charge:FIRE:") for e in r.events))

    def test_oracle_policies_require_explicit_opt_in_and_are_labeled(self):
        # A shield chooser cannot know which incoming charged attack will be
        # fired. Nor can a catcher see the opposing player's future intent.
        lethal = replace(STAY, shield="lethal")
        catch = replace(STAY, switch="catch")
        for a_policy,b_policy in ((lethal,STAY),(STAY,catch),(lethal,catch)):
            with self.subTest(a=a_policy,b=b_policy):
                with self.assertRaisesRegex(ValueError,"Oracle policy"):
                    run_battle(side("a"),side("b"),a_policy,b_policy,max_turns=0)
        record = run_battle(side("a", energy=60), side("b", energy=60),
                            lethal, catch, max_turns=0,
                            allow_oracle_policies=True)
        self.assertEqual(record.oracle_assumptions,
                         ("a:shield_knows_unrevealed_incoming_move",
                          "b:catch_knows_opponent_throw_intent"))
        ordinary = run_battle(side("a"),side("b"),STAY,PROTECT,max_turns=0)
        self.assertEqual(ordinary.oracle_assumptions, ())
        with self.assertRaisesRegex(ValueError,"explicit boolean"):
            run_battle(side("a"),side("b"),STAY,STAY,
                       allow_oracle_policies="false")

    def test_aegislash_overfarm_uses_current_blade_fast_energy(self):
        from ordinary_team_battle import _charged_choice
        shield_fast=Move("AEGISLASH_CHARGE_PSYCHO_CUT","psychic",0,
                         energy_gain=6,turns=2)
        blade_fast=Move("PSYCHO_CUT","psychic",5,energy_gain=9,turns=2)
        s=side("a",energy=36,charged=(CHEAP,))
        s=s.replace_member(replace(s.current,fast=shield_fast,
             special_state=AegislashState("blade"),blade_fast=blade_fast))
        overfarm=replace(STAY,farm="overfarm_one")
        self.assertIsNone(_charged_choice(s,overfarm))
        s=s.replace_current(replace(s.current.combatant,energy=40))
        self.assertEqual(_charged_choice(s,overfarm),CHEAP)

    def test_charged_turn_blocks_next_action_and_allows_floating_fast(self):
        a = side("a", hp=100, energy=30)
        b = side("b", hp=100)
        b = replace(b, pending_fast=2)
        r = run_battle(a, b, STAY, STAY, max_turns=2)
        self.assertEqual(r.reason, "turn_cap")
        self.assertEqual(sum(x.startswith("a:charge:") for x in r.events), 1)
        self.assertGreater(r.b.current.combatant.energy, 0)

    def test_end_of_charge_switch_costs_zero_extra_turns(self):
        # Official 2026 rule: the end-of-Charged Attack swap does not cost
        # an additional half-second turn, unlike a regular quick swap.
        after = replace(STAY, switch="after_charge_first")
        a = side("a", hp=500, energy=30)
        b = side("b", hp=500)
        r = run_battle(a, b, after, STAY, max_turns=1)
        self.assertEqual(r.turns, 1)
        self.assertEqual(r.a.active, 1)
        self.assertEqual(r.a.switch_clock, 90)
        self.assertEqual(r.a.members[0].combatant.energy, 0)
        self.assertTrue(any(e.startswith("a:post_charge_swap:1:turn=1")
                            for e in r.events))
        no_swap = run_battle(a, b, STAY, STAY, max_turns=1)
        self.assertEqual(no_swap.a.active, 0)
        self.assertEqual(no_swap.turns, r.turns)

    def test_post_charge_switch_requires_both_teams_to_have_survivors(self):
        after = replace(STAY, switch="after_charge_first")
        attacker = side("a", energy=60, charged=(NUKE,))
        defender = side("b", hp=30, shields=0)
        fainted_bench = tuple(
            replace(member, combatant=replace(member.combatant, hp=0))
            for member in defender.members[1:]
        )
        last_opponent = replace(defender, members=(defender.current, *fainted_bench))

        terminal = run_battle(attacker, last_opponent, after, STAY)
        self.assertEqual((terminal.winner, terminal.reason, terminal.turns), ("a", "faint", 1))
        self.assertEqual(terminal.a.active, attacker.active)
        self.assertEqual(terminal.a.swaps_used, 0)
        self.assertEqual(terminal.a.switch_clock, 0)
        self.assertFalse(any(":post_charge_swap:" in event for event in terminal.events))

        ongoing = run_battle(attacker, defender, after, STAY, max_turns=1)
        self.assertEqual(ongoing.b.members[0].combatant.hp, 0)
        self.assertEqual(ongoing.a.active, 1)
        self.assertIn("a:post_charge_swap:1:turn=1", ongoing.events)

    def test_simultaneous_cmp_public_stages_clamp_the_combined_effect(self):
        boost = Move("BOOST", "normal", 1, energy_cost=30, buff_apply_chance=1,
                     buffs_self=(2, 0))
        drop = Move("DROP", "normal", 1, energy_cost=30, buff_apply_chance=1,
                    buffs_opponent=(-2, 0))
        a = side("a", energy=30, charged=(boost,))
        a = a.replace_current(replace(a.current.combatant, attack_stage=4))
        b = side("b", energy=30, charged=(drop,))
        observed = {}

        def observe(phase, history_a, history_b):
            if phase == "after_charged":
                observed["a"] = history_b.members[history_b.active_seen_index]

        policy = replace(STAY, cmp_tie="simultaneous")
        result = run_battle(a, b, policy, STAY, max_turns=1, public_observer=observe)
        self.assertEqual(result.a.current.combatant.attack_stage, 4)
        self.assertEqual(observed["a"].attack_stage_range, (-4, 4))

    def test_simultaneous_charges_allow_both_post_charge_swaps(self):
        after = replace(STAY, switch="after_charge_first")
        r = run_battle(side("a", hp=500, energy=30),
                       side("b", hp=500, energy=30),
                       after, after, max_turns=1)
        self.assertEqual((r.a.active, r.b.active), (1, 1))
        self.assertEqual((r.a.switch_clock, r.b.switch_clock), (90, 90))
        self.assertEqual(r.turns, 1)
        self.assertEqual(sum("post_charge_swap" in e for e in r.events), 2)

    def test_second_charged_move_waits_through_the_post_charge_turn(self):
        # PvPoke a8c8179 Battle.js:329–343 blocks even a fully funded charge.
        a, b = side("a", hp=500, energy=60), side("b", hp=500, shields=0)
        blocked = run_battle(a, b, STAY, STAY, max_turns=2)
        self.assertEqual(_charge_turn_numbers(blocked), [1])
        self.assertEqual(blocked.a.current.combatant.energy, 30)
        resumed = run_battle(a, b, STAY, STAY, max_turns=3)
        self.assertEqual(_charge_turn_numbers(resumed), [1, 3])

    def test_four_turn_fast_completes_in_the_post_charge_turn(self):
        # PvPoke a8c8179 Battle.js:405–410 lands a queued fast even when
        # its usual duration has not elapsed. Lines 341–343 block a new one.
        long_fast = Move("FOUR_TURN_FAST", "normal", 20,
                         energy_gain=11, turns=4)
        b = side("b", hp=500)
        b = b.replace_member(replace(b.current, fast=long_fast))
        a = side("a", hp=500, energy=30)
        charge = run_battle(a, b, STAY, STAY, max_turns=1)
        self.assertEqual((charge.b.current.combatant.energy, charge.b.pending_fast), (0, 3))
        post_charge = run_battle(a, b, STAY, STAY, max_turns=2)
        self.assertEqual((post_charge.b.current.combatant.energy, post_charge.b.pending_fast), (11, 0))
        self.assertEqual((post_charge.a.current.combatant.energy, post_charge.a.pending_fast), (0, 0))
        resumed = run_battle(a, b, STAY, STAY, max_turns=3)
        self.assertEqual((resumed.b.current.combatant.energy, resumed.b.pending_fast), (11, 3))
        completed = run_battle(a, b, STAY, STAY, max_turns=6)
        self.assertEqual((completed.b.current.combatant.energy, completed.b.pending_fast), (22, 0))

    def test_third_charged_slot_cannot_sneak_into_ordinary_simulator(self):
        from dataclasses import replace
        m=side("a").current
        with self.assertRaisesRegex(SpecialMechanicRequired,"third charged"):
            replace(m,charged=(CHEAP,NUKE,Move("X","normal",45,energy_cost=35)))
        with self.assertRaisesRegex(ValueError,"duplicate charged"):
            replace(m,charged=(CHEAP,CHEAP))

    def test_side_state_rejects_truthy_shields_and_fractional_clocks(self):
        state=side("a")
        for field,value in (("active",True),("shields",True),
                            ("pending_fast",1.5),("switch_clock",False),
                            ("swaps_used",-1),("swaps_used",0.25)):
            with self.subTest(field=field,value=value):
                with self.assertRaisesRegex(ValueError,
                                             "members|clock|integer"):
                    replace(state,**{field:value})

    def test_simulation_caps_must_be_unambiguous_integers(self):
        a,b=side("a"),side("b")
        for bad in (True,1.5,"8",-1):
            with self.subTest(value=bad):
                with self.assertRaisesRegex(ValueError,"caps"):
                    run_battle(a,b,STAY,STAY,max_turns=bad)
        for bad in (True,2.5,0):
            with self.subTest(value=bad):
                with self.assertRaisesRegex(ValueError,"caps"):
                    run_battle(a,b,STAY,STAY,max_events=bad)

    def test_incomplete_cap_does_not_become_a_win(self):
        r = run_battle(side("a", hp=100), side("b", hp=100), STAY, STAY, max_turns=0)
        self.assertIsNone(r.winner)
        self.assertEqual(r.reason, "turn_cap")

    def test_unsupported_mechanics_fail_closed(self):
        special = Move("SPECIAL", "normal", 20, energy_cost=30, damage_method="percent")
        with self.assertRaises(SpecialMechanicRequired):
            side("a", charged=(special,))
        chance = replace(CHEAP, buff_apply_chance=.5)
        s = side("a", charged=(chance,))
        with self.assertRaises(SpecialMechanicRequired):
            run_battle(s, side("b"), STAY, STAY)
        seeded = run_battle(s, side("b"), STAY, STAY, chance_seed=42)
        self.assertEqual(seeded.reason, "faint")
        self.assertTrue(any("effect=" in x for x in seeded.events))

    def test_mimikyu_disguise_first_unshielded_charge_and_switch_persistence(self):
        from ordinary_team_battle import _charge
        s = side("m", hp=80, shields=0)
        s = s.replace_member(replace(s.current, special_state=MimikyuState()))
        attacker = side("a", hp=80, energy=60)
        attacker, s, event = _charge(attacker, s, NUKE, STAY, STAY, None)
        self.assertEqual(s.current.combatant.hp, 79)
        self.assertTrue(s.current.special_state.busted)
        self.assertEqual(s.current.combatant.defense_stage, -1)
        s = s.swap(1)
        self.assertEqual(s.members[0].combatant.defense_stage, -1)
        self.assertIn("damage=1", event)

    def test_morpeko_aura_wheel_toggles_and_resets_after_switch(self):
        from ordinary_team_battle import _charge
        electric = Move("AURA_WHEEL_ELECTRIC", "electric", 100, energy_cost=45)
        dark = replace(electric, move_id="AURA_WHEEL_DARK", move_type="dark")
        s = side("p", hp=150, energy=100, charged=(electric,))
        s = s.replace_member(replace(s.current, special_state=MorpekoState(), aura_wheel_dark=dark))
        defender = side("d", hp=150)
        s, defender, first = _charge(s, defender, electric, STAY, STAY, None)
        self.assertEqual(s.current.special_state.form, "hangry")
        switched = s.swap(1)
        self.assertEqual(switched.members[0].special_state.form, "full_belly")
        s, defender, second = _charge(s, defender, electric, STAY, STAY, None)
        self.assertIn("AURA_WHEEL_ELECTRIC", first)
        self.assertIn("AURA_WHEEL_DARK", second)
        self.assertEqual(s.current.special_state.form, "full_belly")
        s = s.swap(1)
        self.assertEqual(s.members[0].special_state.form, "full_belly")

    def test_cramorant_missile_reacts_and_resets_on_switch(self):
        from ordinary_team_battle import _charge
        surf = Move("SURF", "water", 65, energy_cost=40)
        cr = side("cr", hp=100, energy=40, charged=(surf,))
        cr = cr.replace_member(replace(cr.current, special_state=CramorantState()))
        opp = side("o", hp=100, energy=60)
        cr, opp, _ = _charge(cr, opp, surf, STAY, STAY, None)
        self.assertIn(cr.current.special_state.form, ("gulping", "gorging"))
        hp = opp.current.combatant.hp
        opp, cr, event = _charge(opp, cr, NUKE, STAY, STAY, None)
        self.assertEqual(cr.current.special_state.form, "base")
        self.assertLess(opp.current.combatant.hp, hp)
        self.assertIn("missile=", event)

    def test_aegislash_blade_attack_cmp_and_shield_reset(self):
        from ordinary_team_battle import _charge, _fast
        stats = AegislashFormStats(70, 190, 190, 70)
        shield_fast = Move("AEGISLASH_CHARGE_PSYCHO_CUT", "psychic", 0, energy_gain=6, turns=2)
        blade_fast = Move("PSYCHO_CUT", "psychic", 5, energy_gain=9, turns=2)
        aegis = side("aegis", hp=100, attack=70, energy=60)
        aegis = aegis.replace_member(replace(aegis.current, fast=shield_fast,
                             special_state=AegislashState(), blade_fast=blade_fast,
                             aegislash_stats=stats))
        opp = side("o", hp=100)
        aegis, opp, _ = _charge(aegis, opp, NUKE, STAY, STAY, None)
        self.assertEqual(aegis.current.special_state.form, "blade")
        self.assertEqual(aegis.current.combatant.attack, 190)
        self.assertEqual(_fast(aegis).move_id, "PSYCHO_CUT")
        aegis = aegis.swap(1)
        self.assertEqual(aegis.members[0].special_state.form, "shield")
        self.assertEqual(aegis.members[0].combatant.attack, 70)

    def test_legacy_positional_mega_member_constructor_keeps_existing_field_order(self):
        extra=Move('EXTRA_PLUS','normal',80,energy_cost=50,is_mega_move=True)
        existing=side('legacy').current
        member=Member(existing.combatant,existing.fast,(existing.charged[0],extra),
                      None,None,None,None,True,1.0)
        self.assertTrue(member.mega_third_enabled)
        self.assertEqual(member.mega_move_multiplier,1.0)
        self.assertIsNone(member.minior_stats)


if __name__ == "__main__":
    unittest.main()

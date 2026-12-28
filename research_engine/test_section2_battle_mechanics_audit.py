"""Section 2 battle-engine audit regressions for Season 29 / December 2026.

These checks lock the ordinary turn resolver against the published GBL rules
used by this repository: underlying-Attack CMP, the 45-second / 90-turn switch
clock, charge-before-fast resolution, energy cap, stage timing, simultaneous
knockouts, and seeded chance effects. They do not certify live replay parity.
"""
import sys
import unittest
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from battle_state_core import (
    ENERGY_CAP, SWITCH_CLOCK_TURNS, Combatant, Move, cmp_order, ordinary_damage,
)
from elapsed_clock import PVP_TURN_MS, SWITCH_COOLDOWN_MS
from ordinary_team_battle import Member, SideState, run_battle
from scenario_policy_battery import Policy
from special_mechanics_state import AegislashFormStats, AegislashState

from countercurrent.catalog import Catalog, best_legal_level, load_reference_cpm
from countercurrent.shield_duel import duel, make_fighter


FAST = Move("F", "normal", 5, energy_gain=5, turns=1)
FAST2 = Move("F2", "normal", 4, energy_gain=8, turns=2)
CHEAP = Move("C", "normal", 40, energy_cost=40)
NUKE = Move("N", "normal", 100, energy_cost=50)
CLOSE = Move("CC", "normal", 80, energy_cost=45, buff_apply_chance=1,
             buff_target="self", buffs=(0, -2))
NIGHT = Move("NS", "dark", 50, energy_cost=35, buff_apply_chance=0.5,
             buff_target="self", buffs=(2, 0))
STAY = Policy("preserve", "cheap", "throw_ready", "stay", False, "a")
SIM = replace(STAY, cmp_tie="simultaneous")
PROTECT = replace(STAY, shield="protect")
AFTER = replace(STAY, switch="after_charge_first")
QUICK = replace(STAY, switch="swap_first")


def side(prefix, *, hp=200, attack=100, defense=100, energy=0, shields=0,
         fast=FAST, charged=(CHEAP,), shadow=False, stages=(0, 0),
         pending=0, clock=0, faint_bench=False, n=3):
    members = []
    for i in range(n):
        members.append(Member(
            Combatant(prefix + str(i), ("normal",), attack, defense, hp,
                      0 if faint_bench and i else hp,
                      energy=energy if i == 0 else 0,
                      shadow=shadow if i == 0 else False,
                      attack_stage=stages[0] if i == 0 else 0,
                      defense_stage=stages[1] if i == 0 else 0),
            fast, charged if isinstance(charged, tuple) else (charged,)))
    return SideState(tuple(members), shields=shields, pending_fast=pending,
                     switch_clock=clock)


def charge_actors(record):
    return [event.split(":")[0] for event in record.events if ":charge:" in event]


class Section2BattleMechanicsAuditTests(unittest.TestCase):
    def test_switch_clock_constants_are_the_current_45_second_rule(self):
        self.assertEqual(SWITCH_CLOCK_TURNS, 90)
        self.assertEqual(SWITCH_COOLDOWN_MS, 45_000)
        self.assertEqual(PVP_TURN_MS, 500)
        self.assertEqual(SWITCH_CLOCK_TURNS * PVP_TURN_MS, SWITCH_COOLDOWN_MS)
        swapped = side("a").swap(1)
        self.assertEqual(swapped.switch_clock, SWITCH_CLOCK_TURNS)

    def test_cmp_uses_underlying_attack_not_stages_or_shadow(self):
        shadow_boosted = Combatant("a", ("normal",), 110, 100, 200, 200,
                                   attack_stage=4, shadow=True)
        plain = Combatant("b", ("normal",), 120, 100, 200, 200, attack_stage=-4)
        self.assertGreater(shadow_boosted.damage_attack, plain.damage_attack)
        self.assertEqual(cmp_order(shadow_boosted, plain), ("b", "a"))

        left = side("a", hp=400, attack=110, energy=50, charged=(NUKE,),
                    shadow=True, stages=(4, 0))
        right = side("b", hp=400, attack=120, energy=50, charged=(NUKE,),
                     stages=(-4, 0))
        record = run_battle(left, right, STAY, STAY, max_turns=1)
        self.assertEqual(charge_actors(record), ["b", "a"])

    def test_sequential_cmp_applies_first_debuff_before_second_damage(self):
        left = side("a", hp=300, attack=150, energy=45, charged=(CLOSE,))
        right = side("b", hp=300, attack=100, energy=50, charged=(NUKE,))
        record = run_battle(left, right, STAY, STAY, max_turns=1)
        self.assertEqual(charge_actors(record), ["a", "b"])
        attacker = Combatant("a0", ("normal",), 150, 100, 300, 300)
        defender = Combatant("b0", ("normal",), 100, 100, 300, 300)
        first = ordinary_damage(attacker, defender, CLOSE)
        second = ordinary_damage(defender, replace(attacker, defense_stage=-2), NUKE)
        self.assertEqual(record.a.members[0].combatant.defense_stage, -2)
        self.assertEqual(record.b.members[0].combatant.hp, 300 - first)
        self.assertEqual(record.a.members[0].combatant.hp, 300 - second)
        self.assertGreater(second, ordinary_damage(defender, attacker, NUKE))

    def test_exact_attack_tie_simultaneous_default_resolves_both_charges(self):
        left = side("a", hp=40, attack=120, energy=50, charged=(NUKE,), faint_bench=True)
        right = side("b", hp=40, attack=120, energy=50, charged=(NUKE,), faint_bench=True)
        record = run_battle(left, right, SIM, SIM, max_turns=3)
        self.assertEqual(charge_actors(record), ["a", "b"])
        self.assertEqual((record.winner, record.reason), (None, "faint"))
        self.assertEqual((record.a.remaining, record.b.remaining), ((), ()))

    def test_first_cmp_knockout_cancels_second_charge_without_spending_energy(self):
        left = side("a", hp=80, attack=160, energy=50, charged=(NUKE,))
        right = side("b", hp=20, attack=110, energy=50, charged=(NUKE,))
        record = run_battle(left, right, STAY, STAY, max_turns=1)
        self.assertEqual(charge_actors(record), ["a"])
        self.assertEqual(record.b.members[0].combatant.hp, 0)
        self.assertEqual(record.b.members[0].combatant.energy, 50)

    def test_charged_knockout_suppresses_the_victims_finishing_fast(self):
        charger = side("a", hp=80, attack=150, energy=40, charged=(CHEAP,))
        victim = side("b", hp=1, attack=150, pending=1)
        record = run_battle(charger, victim, STAY, STAY, max_turns=1)
        self.assertEqual(record.b.members[0].combatant.hp, 0)
        self.assertEqual(record.b.members[0].combatant.energy, 0)
        self.assertEqual(record.a.members[0].combatant.hp, 80)

    def test_charge_resolves_before_a_lethal_fast_and_self_debuff_applies_first(self):
        charger = side("a", hp=200, energy=45, charged=(CLOSE,))
        sneaker = side("b", hp=200, attack=100, pending=1)
        record = run_battle(charger, sneaker, STAY, STAY, max_turns=1)
        self.assertEqual(record.a.members[0].combatant.defense_stage, -2)
        leaked = ordinary_damage(
            sneaker.current.combatant,
            replace(charger.current.combatant, defense_stage=-2),
            FAST)
        self.assertEqual(record.a.members[0].combatant.hp, 200 - leaked)
        self.assertEqual(record.b.current.combatant.energy, FAST.energy_gain)

    def test_energy_is_capped_at_100(self):
        farm = Move("G", "normal", 1, energy_gain=8, turns=1)
        expensive = Move("H", "normal", 40, energy_cost=99)
        left = side("a", hp=500, energy=98, charged=(expensive,), fast=farm)
        right = side("b", hp=500, charged=(expensive,), fast=farm)
        record = run_battle(left, right, STAY, STAY, max_turns=1)
        self.assertEqual(record.a.current.combatant.energy, ENERGY_CAP)
        self.assertFalse(any(event.startswith("a:charge:") for event in record.events))

    def test_shield_reduces_charge_damage_to_one_and_still_applies_effects(self):
        left = side("a", hp=200, energy=45, charged=(CLOSE,))
        right = side("b", hp=200, shields=1)
        record = run_battle(left, right, STAY, PROTECT, max_turns=1)
        self.assertEqual(record.b.members[0].combatant.hp, 199)
        self.assertEqual(record.b.shields, 0)
        self.assertEqual(record.a.members[0].combatant.defense_stage, -2)

    def test_switch_clock_ticks_on_charge_and_post_charge_pause_turns(self):
        left = side("a", hp=500, energy=40, charged=(CHEAP,), clock=5)
        right = side("b", hp=500)
        after_charge = run_battle(left, right, STAY, STAY, max_turns=1)
        after_pause = run_battle(left, right, STAY, STAY, max_turns=2)
        self.assertEqual(after_charge.a.switch_clock, 4)
        self.assertEqual(after_pause.a.switch_clock, 3)

    def test_quick_swap_costs_one_turn_and_post_charge_swap_costs_zero(self):
        left = side("a", hp=500, energy=40, charged=(CHEAP,))
        right = side("b", hp=500)
        quick = run_battle(side("a", hp=500), right, QUICK, STAY, max_turns=1)
        self.assertEqual((quick.a.active, quick.a.switch_clock, quick.turns), (1, 89, 1))
        post = run_battle(left, right, AFTER, STAY, max_turns=1)
        self.assertEqual((post.a.active, post.a.switch_clock, post.turns), (1, 90, 1))
        self.assertTrue(any(event.startswith("a:post_charge_swap:1:turn=1")
                            for event in post.events))

    def test_forced_replacement_costs_zero_turns_and_preserves_the_clock(self):
        fainted = side("a", hp=50, clock=17)
        fainted = fainted.replace_current(replace(fainted.current.combatant, hp=0))
        record = run_battle(fainted, side("b", hp=50), STAY, STAY, max_turns=0)
        self.assertEqual((record.turns, record.a.active, record.a.switch_clock), (0, 1, 17))

    def test_voluntary_swap_resets_stages_and_keeps_energy(self):
        left = side("a", hp=200, energy=22, stages=(3, -2), charged=(NUKE,))
        record = run_battle(left, side("b", hp=200), QUICK, STAY, max_turns=1)
        self.assertEqual(record.a.active, 1)
        self.assertEqual(record.a.members[0].combatant.attack_stage, 0)
        self.assertEqual(record.a.members[0].combatant.defense_stage, 0)
        self.assertEqual(record.a.members[0].combatant.energy, 22)

    def test_turn_cap_stays_unresolved_instead_of_inventing_a_timeout_winner(self):
        record = run_battle(side("a", hp=500), side("b", hp=400), STAY, STAY, max_turns=4)
        self.assertIsNone(record.winner)
        self.assertEqual(record.reason, "turn_cap")

    def test_chance_effects_require_a_seed_and_are_deterministic(self):
        left = side("a", hp=200, energy=35, charged=(NIGHT,))
        right = side("b", hp=200)
        with self.assertRaisesRegex(Exception, "chance effect requires explicit seeded sampling"):
            run_battle(left, right, STAY, STAY, max_turns=3)
        first = run_battle(left, right, STAY, STAY, max_turns=8, chance_seed=7)
        second = run_battle(left, right, STAY, STAY, max_turns=8, chance_seed=7)
        self.assertEqual(first.events, second.events)
        self.assertTrue(any("effect=" in event for event in first.events))

    def test_simultaneous_chance_rolls_are_independent_and_seeded(self):
        left = side("a", hp=200, energy=35, charged=(NIGHT,))
        right = side("b", hp=200, energy=35, charged=(NIGHT,))
        seen = set()
        for seed in range(12):
            record = run_battle(left, right, SIM, SIM, max_turns=1, chance_seed=seed)
            seen.add((record.a.current.combatant.attack_stage,
                      record.b.current.combatant.attack_stage))
        self.assertTrue({(0, 0), (2, 0), (0, 2), (2, 2)} & seen)
        self.assertTrue(any(pair[0] != pair[1] for pair in seen))

    def test_aegislash_cmp_uses_the_current_forme_attack(self):
        stats = AegislashFormStats(70, 190, 190, 70)
        shield_fast = Move("AEGISLASH_CHARGE_PSYCHO_CUT", "psychic", 0,
                           energy_gain=6, turns=2)
        blade_fast = Move("PSYCHO_CUT", "psychic", 5, energy_gain=9, turns=2)

        def aegis(form):
            attack, defense = (70, 190) if form == "shield" else (190, 70)
            members = []
            for i in range(3):
                members.append(Member(
                    Combatant("aegis" + str(i), ("steel", "ghost"), attack, defense,
                              150, 150, energy=50 if i == 0 else 0),
                    shield_fast, (NUKE,), special_state=AegislashState(form),
                    blade_fast=blade_fast, aegislash_stats=stats))
            return SideState(tuple(members), shields=0)

        opponent = side("o", hp=400, attack=100, energy=50, charged=(NUKE,))
        shield_form = run_battle(aegis("shield"), opponent, STAY, STAY, max_turns=1)
        blade_form = run_battle(aegis("blade"), opponent, STAY, STAY, max_turns=1)
        self.assertEqual(charge_actors(shield_form)[0], "b")
        self.assertEqual(charge_actors(blade_form)[0], "a")
        self.assertEqual(shield_form.a.members[0].combatant.attack, 190)

    def test_native_and_exhaustive_one_charge_duels_agree(self):
        catalog = Catalog.pinned()
        cpms = load_reference_cpm()
        pairs = (
            ("azumarill", "lanturn"),
            ("medicham", "altaria"),
            ("registeel", "skarmory"),
            ("swampert", "umbreon"),
        )
        protect = Policy("protect", "cheap", "throw_ready", "stay", False, "simultaneous")

        def pick(species):
            fast = next(move_id for move_id in species["fastMoves"] if move_id in catalog.moves)
            charged = next(move_id for move_id in species["chargedMoves"]
                           if move_id in catalog.moves
                           and Move.from_gm(catalog.moves[move_id]).buff_apply_chance in (0, 1)
                           and not Move.from_gm(catalog.moves[move_id]).damage_method)
            return Move.from_gm(catalog.moves[fast]), (Move.from_gm(catalog.moves[charged]),)

        def native_side(species_id, stats, types, fast, charged, shields):
            member = Member(Combatant(species_id, types, stats.attack, stats.defense,
                                      stats.hp, stats.hp), fast, charged)
            fainted = replace(member, combatant=replace(member.combatant, hp=0,
                                                        species_id=species_id + "_faint"))
            return SideState((member, fainted, fainted), shields=shields)

        for left_id, right_id in pairs:
            left_species, right_species = catalog.species[left_id], catalog.species[right_id]
            left_stats = best_legal_level(left_species, (1, 15, 14), cpms, cp_cap=1500)
            right_stats = best_legal_level(right_species, (1, 15, 14), cpms, cp_cap=1500)
            left_fast, left_charged = pick(left_species)
            right_fast, right_charged = pick(right_species)
            for shields in (0, 1):
                with self.subTest(left=left_id, right=right_id, shields=shields):
                    duel_result = duel(
                        make_fighter(left_id, tuple(left_species["types"]), left_stats.attack,
                                     left_stats.defense, left_stats.hp, False, left_fast, left_charged),
                        make_fighter(right_id, tuple(right_species["types"]), right_stats.attack,
                                     right_stats.defense, right_stats.hp, False, right_fast, right_charged),
                        shields, shields, plan_for=None)
                    native = run_battle(
                        native_side(left_id, left_stats, tuple(left_species["types"]),
                                    left_fast, left_charged, shields),
                        native_side(right_id, right_stats, tuple(right_species["types"]),
                                    right_fast, right_charged, shields),
                        protect, protect, max_turns=360)
                    self.assertEqual(
                        (native.winner, native.a.members[0].combatant.hp,
                         native.b.members[0].combatant.hp, native.turns),
                        (duel_result.winner, duel_result.hp_a, duel_result.hp_b, duel_result.turns))

    def test_seeded_chance_duels_agree_between_native_and_exhaustive_engines(self):
        fast = Move("F", "dark", 3, energy_gain=4, turns=2)
        left = make_fighter("a", ("dark",), 120, 110, 140, False, fast, (NIGHT,))
        right = make_fighter("b", ("normal",), 110, 120, 140, False, fast, (CHEAP,))

        def native_side(species_id, attack, defense, hp, types, charged):
            member = Member(Combatant(species_id, types, attack, defense, hp, hp), fast, charged)
            fainted = replace(member, combatant=replace(member.combatant, hp=0,
                                                        species_id=species_id + "f"))
            return SideState((member, fainted, fainted), shields=0)

        stay = Policy("preserve", "cheap", "throw_ready", "stay", False, "simultaneous")
        for seed in range(8):
            with self.subTest(seed=seed):
                duel_result = duel(left, right, 0, 0, plan_for=None, chance_seed=seed)
                native = run_battle(
                    native_side("a", 120, 110, 140, ("dark",), (NIGHT,)),
                    native_side("b", 110, 120, 140, ("normal",), (CHEAP,)),
                    stay, stay, max_turns=360, chance_seed=seed)
                self.assertEqual(
                    (native.winner, native.a.members[0].combatant.hp, native.b.members[0].combatant.hp),
                    (duel_result.winner, duel_result.hp_a, duel_result.hp_b))


if __name__ == "__main__":
    unittest.main()

"""Source-backed 2026 turn boundaries that the published rules actually state.

Official rules used here:
https://pokemongo.com/news/pvp-updates2026

Covered from that page: end-of-turn fast damage and energy, one-turn ties,
charged effects before a fast that finishes in the charged sequence, a charged
attack still resolving on the turn a fast would faint its user, quick-swap
cost of one turn, and zero-turn forced and end-of-charge swaps.

Not covered, and not changed: pending-fast swap blocking, a charged KO
suppressing the victim's finishing fast, CMP, the 90-turn cooldown length,
stage reset, live recordings, and exceptional forms. Those ids live in
source_fact_chain.UNVERIFIED_BOUNDARIES.
"""
import unittest
from dataclasses import replace

from battle_state_core import Combatant, Move, ordinary_damage
from ordinary_team_battle import Member, SideState, _charge, run_battle
from scenario_policy_battery import Policy
from source_fact_chain import load_pinned_gamemaster, slot_census


STAY = Policy("outcome_tree", "cheap", "throw_ready", "stay", False, "a")
AFTER = replace(STAY, switch="after_charge_first")
QUICK = replace(STAY, switch="swap_first")


def move_by_id(raw, move_id):
    return Move.from_gm(next(row for row in raw["moves"] if row["moveId"] == move_id))


def side(prefix, fast, charged, *, hp=1000, attack=100, defense=100, energy=0,
         shields=0, pending=0, attack_stage=0, defense_stage=0):
    members = []
    for index in range(3):
        combatant = Combatant(
            f"{prefix}{index}", ("normal",), attack, defense, hp, hp,
            energy=energy if index == 0 else 0,
            attack_stage=attack_stage if index == 0 else 0,
            defense_stage=defense_stage if index == 0 else 0)
        members.append(Member(combatant, fast, (charged,)))
    return SideState(tuple(members), shields=shields, pending_fast=pending)


class SourceTurnBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = load_pinned_gamemaster()
        cls.census = slot_census(cls.raw)
        cls.fast = {turns: move_by_id(cls.raw, move_id)
                    for turns, move_id in cls.census["fast_example_by_turns"].items()}
        cls.filler = move_by_id(cls.raw, "STRUGGLE")
        cls.self_debuff = move_by_id(cls.raw, "CLOSE_COMBAT")

    def test_each_pinned_fast_duration_credits_energy_once_on_its_final_turn(self):
        self.assertEqual(set(self.fast), {1, 2, 3, 4, 5})
        for turns, fast in self.fast.items():
            with self.subTest(move=fast.move_id, turns=turns):
                self.assertLess(fast.energy_gain, self.filler.energy_cost)
                attacker = side("a", fast, self.filler, hp=1000, energy=0)
                defender = side("b", fast, self.filler, hp=1000, attack=80, defense=120)
                record = run_battle(attacker, defender, STAY, STAY, max_turns=turns)
                damage = ordinary_damage(defender.current.combatant, attacker.current.combatant, fast)
                self.assertEqual(record.reason, "turn_cap")
                self.assertEqual(record.turns, turns)
                self.assertEqual(record.a.pending_fast, 0)
                self.assertEqual(record.b.pending_fast, 0)
                self.assertEqual(record.a.current.combatant.energy, fast.energy_gain)
                self.assertEqual(record.b.current.combatant.energy, fast.energy_gain)
                capped = side("a", fast, self.filler, hp=1000, energy=95)
                capped_result = run_battle(capped, side("b", fast, self.filler, hp=1000, attack=80),
                                          STAY, STAY, max_turns=turns)
                self.assertEqual(capped_result.a.current.combatant.energy,
                                 min(100, 95 + fast.energy_gain))
                self.assertFalse(any(event.startswith("a:charge:") for event in capped_result.events))
                self.assertEqual(record.a.current.combatant.hp, 1000 - damage)
                self.assertFalse(any(event.startswith("a:charge:") or event.startswith("b:charge:")
                                     for event in record.events))
                self.assertFalse(record.eligible_for_strategic_ranking)

    def test_charge_resolves_before_a_finishing_fast_and_still_resolves_if_that_fast_is_lethal(self):
        fast = self.fast[1]
        charger = side("a", fast, self.self_debuff, hp=500, energy=self.self_debuff.energy_cost)
        incoming = side("b", fast, self.filler, hp=500, attack=180, defense=100, pending=1)
        preview_a, preview_b, _event = _charge(
            charger, incoming, self.self_debuff, STAY, STAY, None, forced_shield=False)
        self.assertEqual(preview_a.current.combatant.defense_stage, -2)
        leaked = ordinary_damage(preview_b.current.combatant,
                                 preview_a.current.combatant, fast)
        unboosted = ordinary_damage(incoming.current.combatant,
                                    charger.current.combatant, fast)
        self.assertGreater(leaked, unboosted)
        record = run_battle(charger, incoming, STAY, STAY, max_turns=1)
        self.assertLess(record.a.members[0].combatant.hp, 500)
        self.assertEqual(record.b.current.combatant.energy, fast.energy_gain)
        self.assertTrue(any("CLOSE_COMBAT" in event for event in record.events))

        lethal_hp = ordinary_damage(
            Combatant("b0", ("normal",), 180, 100, 500, 500),
            Combatant("a0", ("normal",), 100, 100, 500, 500),
            fast)
        lethal = side("a", fast, self.filler, hp=lethal_hp, energy=self.filler.energy_cost)
        survivor = side("b", fast, self.filler, hp=1000, attack=180, defense=100, pending=1)
        fainted = run_battle(lethal, survivor, STAY, STAY, max_turns=1)
        self.assertEqual(fainted.a.members[0].combatant.hp, 0)
        self.assertEqual(fainted.b.current.combatant.energy, fast.energy_gain)
        self.assertTrue(any(event.startswith("a:charge:STRUGGLE") for event in fainted.events))
        self.assertFalse(fainted.eligible_for_strategic_ranking)

    def test_charged_knockout_does_not_apply_the_victims_finishing_fast(self):
        # Current engine behavior. The official leak sentence does not say
        # whether a Pokémon fainted by the Charged Attack still lands its fast.
        fast = self.fast[1]
        charger = side("a", fast, self.filler, hp=500, attack=200,
                       energy=self.filler.energy_cost)
        victim = side("b", fast, self.filler, hp=1, attack=200, pending=1)
        record = run_battle(charger, victim, STAY, STAY, max_turns=1)
        self.assertEqual(record.b.members[0].combatant.hp, 0)
        self.assertEqual(record.b.members[0].combatant.energy, 0)
        self.assertTrue(any(event.startswith("a:charge:STRUGGLE") for event in record.events))
        self.assertNotIn("b:charge:", " ".join(record.events))

    def test_both_end_of_charge_swaps_cost_no_turn_and_clear_recorded_stages(self):
        fast = self.fast[1]
        charged = self.self_debuff
        left = side("a", fast, charged, hp=800, energy=charged.energy_cost,
                    attack_stage=3, defense_stage=-2)
        right = side("b", fast, charged, hp=800, attack=90, energy=charged.energy_cost,
                     attack_stage=2, defense_stage=-1)
        record = run_battle(left, right, AFTER, AFTER, max_turns=1)
        self.assertEqual(record.turns, 1)
        self.assertEqual((record.a.active, record.b.active), (1, 1))
        self.assertEqual((record.a.switch_clock, record.b.switch_clock), (90, 90))
        for label, state, spent in (("a", record.a, charged.energy_cost),
                                    ("b", record.b, charged.energy_cost)):
            exited = state.members[0].combatant
            self.assertEqual((exited.attack_stage, exited.defense_stage), (0, 0), label)
            self.assertEqual(exited.energy, 0)
            self.assertEqual(state.swaps_used, 1)
        self.assertEqual(sum("post_charge_swap" in event for event in record.events), 2)
        quick = run_battle(side("a", fast, charged, hp=800),
                           side("b", fast, charged, hp=800, attack=90),
                           QUICK, STAY, max_turns=1)
        self.assertEqual(quick.a.switch_clock, 89)
        self.assertEqual(quick.turns, 1)

    def test_consumed_multi_turn_fast_allows_post_charge_swap(self):
        long_fast = self.fast[5]
        short = self.fast[1]
        charger = side("a", short, self.filler, hp=800, energy=self.filler.energy_cost)
        sneaking = side("b", long_fast, self.filler, hp=800, attack=90)
        record = run_battle(charger, sneaking, AFTER, AFTER, max_turns=1)
        self.assertEqual(record.a.active, 1)
        self.assertEqual(record.a.switch_clock, 90)
        # Owner R5: that fast is consumed and resolves after the charge, so
        # it no longer blocks this zero-turn post-charge swap.
        self.assertEqual(record.b.active, 1)
        self.assertEqual(record.b.switch_clock, 90)
        self.assertEqual(record.b.pending_fast, 0)
        self.assertEqual(record.b.current.combatant.energy, 0)
        self.assertEqual(record.b.members[0].combatant.energy, long_fast.energy_gain)
        self.assertTrue(any(event.startswith("b:post_charge_swap") for event in record.events))
        self.assertEqual(record.animation_elapsed.charged_animations, 1)

    def test_higher_attack_charge_is_recorded_first_and_a_knockout_cancels_the_second(self):
        fast = self.fast[1]
        charged = self.filler
        higher = side("a", fast, charged, hp=800, attack=160, energy=charged.energy_cost)
        lower = side("b", fast, charged, hp=800, attack=110, energy=charged.energy_cost)
        record = run_battle(higher, lower, STAY, STAY, max_turns=1)
        charges = [event for event in record.events if ":charge:" in event]
        self.assertEqual([event.split(":")[0] for event in charges], ["a", "b"])
        lethal = side("a", fast, charged, hp=800, attack=160, energy=charged.energy_cost)
        frail = side("b", fast, charged, hp=1, attack=110, energy=charged.energy_cost)
        knocked = run_battle(lethal, frail, STAY, STAY, max_turns=1)
        knocked_charges = [event for event in knocked.events if ":charge:" in event]
        self.assertEqual(len(knocked_charges), 1)
        self.assertTrue(knocked_charges[0].startswith("a:charge:"))
        self.assertEqual(knocked.b.members[0].combatant.hp, 0)

    def test_forced_replacement_still_costs_no_turn(self):
        fast = self.fast[2]
        fainted = side("a", fast, self.filler)
        fainted = fainted.replace_current(replace(fainted.current.combatant, hp=0))
        record = run_battle(fainted, side("b", fast, self.filler), STAY, STAY, max_turns=0)
        self.assertEqual(record.turns, 0)
        self.assertEqual(record.a.active, 1)
        self.assertEqual(record.a.switch_clock, 0)
        self.assertFalse(record.eligible_for_strategic_ranking)


if __name__ == "__main__":
    unittest.main()

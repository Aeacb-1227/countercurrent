import unittest
from dataclasses import replace

from research_engine.battle_state_core import Combatant, Move, ordinary_damage, type_effectiveness
from research_engine.ordinary_team_battle import Member, SideState, run_battle
from research_engine.scenario_policy_battery import Policy

from random import Random

from countercurrent.shield_duel import (
    cmp_attacker_first, duel, hit_damage, make_fighter, should_shield, _apply_stages, _choose,
)


STAY = Policy("outcome_tree", "cheap", "throw_ready", "stay", False, "a")


class ChargeLike:
    chance = 0.5
    self_attack = 0
    self_defense = 0
    opp_attack = -2
    opp_defense = 0


class ShieldDuelTests(unittest.TestCase):
    def test_shielded_pinned_icy_wind_deals_one_damage_and_drops_target_attack(self):
        from countercurrent.catalog import Catalog
        icy_wind = Move.from_gm(Catalog.pinned().moves['ICY_WIND'])
        self.assertEqual(icy_wind.buffs, (-1, 0))
        fast = Move('TEST_FAST', 'normal', 1, energy_gain=1, turns=5)
        unready = Move('TEST_UNREADY', 'normal', 1, energy_cost=100)
        actor = make_fighter('actor', ('ice',), 110, 100, 500, False,
                             fast, (icy_wind,), public_charged=(icy_wind,))
        target = make_fighter('target', ('normal',), 90, 100, 20, False,
                              fast, (unready,), public_charged=(unready,))
        result = duel(actor, target, shields_b=1, start_energy_a=icy_wind.energy_cost,
                      turn_cap=1)
        self.assertEqual(result.charged_throws_a, ('ICY_WIND',))
        self.assertEqual(target.hp - result.hp_b, 1)
        self.assertEqual(result.shields_left_b, 0)
        self.assertEqual(result.stages_b, (-1, 0))

    def test_hit_damage_matches_the_engine_formula(self):
        fast = Move("F", "water", 10, energy_gain=8, turns=1)
        charged = Move("C", "water", 60, energy_cost=35, turns=1)
        fighter = make_fighter("a", ("water",), 120, 100, 100, False, fast, (charged,))
        other = make_fighter("b", ("fire",), 110, 90, 100, True, fast, (charged,))
        attacker = Combatant("a", ("water",), 120, 100, 100, 100)
        defender = Combatant("b", ("fire",), 110, 90, 100, 100, shadow=True)
        eff = type_effectiveness("water", ("fire",))
        self.assertEqual(ordinary_damage(attacker, defender, charged), hit_damage(
            charged.power, fighter.charges[0].stab, 120, 90, eff,
            0, 0, 1.0, other.shadow_defense,
        ))

    def test_single_move_zero_shield_matches_the_team_engine(self):
        fast = Move("F", "normal", 5, energy_gain=10, turns=2)
        charged = Move("C", "normal", 40, energy_cost=30, turns=1)

        def side(prefix, attack):
            members = []
            for i in range(3):
                hp = 80 if i == 0 else 0
                members.append(Member(
                    Combatant(prefix + str(i), ("normal",), attack, 100, 80, hp),
                    fast, (charged,)))
            return SideState(tuple(members), shields=0)

        record = run_battle(side("a", 130), side("b", 100), STAY, STAY, max_turns=80)
        left = make_fighter("a0", ("normal",), 130, 100, 80, False, fast, (charged,))
        right = make_fighter("b0", ("normal",), 100, 100, 80, False, fast, (charged,))
        result = duel(left, right, 0, 0, turn_cap=80)
        self.assertEqual(result.winner, record.winner)
        winner_state = record.a if record.winner == "a" else record.b
        winner_hp = winner_state.members[0].combatant.hp
        self.assertEqual(result.hp_a if result.winner == "a" else result.hp_b, winner_hp)
        self.assertEqual(result.reason, "faint")

    def test_a_shield_turns_the_hit_into_one_damage(self):
        fast = Move("F", "normal", 1, energy_gain=20, turns=1)
        charged = Move("C", "normal", 200, energy_cost=20, turns=1)
        left = make_fighter("a", ("normal",), 200, 100, 200, False, fast, (charged,))
        right = make_fighter("b", ("normal",), 50, 100, 80, False,
                             Move("S", "normal", 1, energy_gain=1, turns=5),
                             (Move("Z", "normal", 1, energy_cost=100, turns=1),))
        shielded = duel(left, right, 0, 1, turn_cap=3)
        open_battle = duel(left, right, 0, 0, turn_cap=3)
        self.assertEqual(open_battle.winner, "a")
        self.assertGreater(shielded.hp_b, open_battle.hp_b)

    def test_higher_attack_wins_cmp_and_ties_are_not_alphabetical(self):
        self.assertEqual(cmp_attacker_first(130, 100, Random(0)), (True, False))
        self.assertEqual(cmp_attacker_first(90, 140, Random(0)), (False, False))
        first = cmp_attacker_first(100, 100, Random(1))
        self.assertTrue(first[1])
        # The function does not take a species id, so spelling cannot decide the tie.
        self.assertEqual(cmp_attacker_first.__code__.co_varnames[:3], ("attack_a", "attack_b", "rng"))

    def test_last_shield_saves_a_faint_and_calls_a_chip(self):
        self.assertTrue(should_shield(50, 40, 1))
        self.assertFalse(should_shield(5, 80, 2))

    def test_partial_buff_moves_the_stage_by_the_printed_chance(self):
        move = ChargeLike()
        atk, defense, opp_atk, opp_def, model = _apply_stages(move, 0, 0, 0, 0, "guaranteed_only")
        self.assertEqual(model, "expected_value_model")
        self.assertAlmostEqual(opp_atk, -1.0)
        self.assertEqual(atk, 0)

    def test_bait_is_thrown_only_when_a_hard_hit_is_also_ready(self):
        fast = Move("F", "normal", 1, energy_gain=20, turns=1)
        bait = Move("BAIT", "normal", 5, energy_cost=35, turns=1)
        nuke = Move("NUKE", "normal", 200, energy_cost=80, turns=1)
        actor = make_fighter("a", ("normal",), 200, 100, 200, False, fast, (bait, nuke))
        victim = make_fighter("b", ("normal",), 50, 80, 100, False, fast, (bait,))
        chosen = _choose(actor, 100, 0, victim, victim.hp, 0, shields_left=2)
        self.assertEqual(chosen.move_id, "BAIT")
        no_shield = _choose(actor, 100, 0, victim, victim.hp, 0, shields_left=0)
        self.assertEqual(no_shield.move_id, "NUKE")
        recorded = duel(actor, victim, 2, 2, turn_cap=25)
        self.assertIn("BAIT", recorded.charged_throws_a)
        self.assertTrue(set(recorded.charged_throws_a) <= {"BAIT", "NUKE"})


    def test_bank_second_thrower_can_decline_after_first_charge_resolves(self):
        # Review fix 3 follow-up: first crashing pair from the bank-policy fuzz.
        # Both sides choose to throw; after A's charge resolves, B's bank choice
        # declines, which takes throw()'s early exit. It must not crash.
        def fighter(name, attack, defense, hp, fast_power, charged):
            fast = Move("F" + name, "water", fast_power, energy_gain=4, turns=2)
            moves = tuple(Move(move_id, move_type, power, energy_cost=cost)
                          for move_id, move_type, power, cost in charged)
            return make_fighter(name, ("grass",), attack, defense, hp, False, fast, moves)

        a = fighter("a", 153, 157, 178, 16, (("Ca0", "normal", 37, 35), ("Ca1", "fire", 117, 35)))
        b = fighter("b", 138, 111, 129, 9, (("Cb0", "normal", 58, 65), ("Cb1", "fire", 93, 70)))
        result = duel(a, b, 1, 1, policy="bank", start_energy_a=27, start_energy_b=57,
                      start_hp_a=67, start_hp_b=85)
        self.assertEqual(result.winner, "a")
        self.assertEqual((result.hp_a, result.hp_b), (30, 0))
        self.assertEqual(result.charged_throws_a, ("Ca1",))
        self.assertEqual(result.charged_throws_b, ("Cb0",))

if __name__ == "__main__":
    unittest.main()

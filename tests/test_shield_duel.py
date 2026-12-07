import unittest

from research_engine.battle_state_core import Combatant, Move, ordinary_damage, type_effectiveness
from research_engine.ordinary_team_battle import Member, SideState, run_battle
from research_engine.scenario_policy_battery import Policy

from countercurrent.shield_duel import duel, hit_damage, make_fighter


STAY = Policy("preserve", "cheap", "throw_ready", "stay", False, "a")


class ShieldDuelTests(unittest.TestCase):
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

    def test_charge_effect_uses_expected_stage(self):
        fast = Move("F", "normal", 20, energy_gain=1)
        plain = Move("Z", "normal", 1, energy_cost=100)
        right = make_fighter("b", ("normal",), 100, 100, 100, False, fast, (plain,))

        for chance, effect, expected_hp in ((0, (1, 0), 83), (.5, (1, 0), 81),
                                             (1, (1, 0), 79), (.5, (0, 0), 83)):
            with self.subTest(chance=chance, effect=effect):
                charge = Move("C", "normal", 0, energy_cost=35,
                              buff_apply_chance=chance, buffs_self=effect)
                left = make_fighter("a", ("normal",), 100, 100, 100, False, fast, (charge,))
                result = duel(left, right, shields_b=1, turn_cap=3,
                              plan_for=None, energy_a=35, trace=True)
                self.assertEqual(result.hp_b, expected_hp)
                self.assertEqual(result.shield_uses, ((1, "b"),))
                self.assertFalse(result.chance_effects_ignored)

    def test_simultaneous_expected_effects_apply_after_both_hits(self):
        fast = Move("F", "normal", 20, energy_gain=1)
        boost = Move("BOOST", "normal", 20, energy_cost=35,
                     buff_apply_chance=.5, buffs_self=(2, 0))
        drop = Move("DROP", "normal", 20, energy_cost=35,
                    buff_apply_chance=.5, buffs_opponent=(-1, 0))
        left = make_fighter("a", ("normal",), 100, 100, 100, False, fast, (boost,))
        right = make_fighter("b", ("normal",), 100, 100, 100, False, fast, (drop,))

        charged = duel(left, right, turn_cap=1, plan_for=None, energy_a=35, energy_b=35)
        self.assertEqual((charged.hp_a, charged.hp_b), (84, 84))
        after_fast = duel(left, right, turn_cap=3, plan_for=None, energy_a=35, energy_b=35)
        self.assertEqual((after_fast.hp_a, after_fast.hp_b), (68, 66))

    def test_seeded_effect_rolls_are_discrete_and_hidden_from_the_planner(self):
        fast = Move("F", "normal", 20, energy_gain=1)
        boost = Move("C", "normal", 0, energy_cost=35,
                     buff_apply_chance=.5, buffs_self=(1, 0))
        left = make_fighter("a", ("normal",), 100, 100, 200, False, fast, (boost,))
        right = make_fighter("b", ("normal",), 100, 100, 100, False, fast,
                             (Move("Z", "normal", 1, energy_cost=100),))
        outcomes = [duel(left, right, shields_b=1, turn_cap=3, energy_a=35, trace=True,
                         chance_seed=seed) for seed in (1, 2)]
        self.assertEqual([result.charges for result in outcomes], [((1, "a", "C"),)] * 2)
        self.assertEqual([result.hp_b for result in outcomes], [79, 83])
        self.assertEqual([result.shield_uses for result in outcomes], [((1, "b"),)] * 2)


if __name__ == "__main__":
    unittest.main()

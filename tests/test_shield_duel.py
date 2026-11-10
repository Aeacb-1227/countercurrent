import unittest
from dataclasses import replace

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


if __name__ == "__main__":
    unittest.main()

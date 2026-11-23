import unittest

from countercurrent.shield_duel import duel, make_fighter
from research_engine.battle_state_core import Move


def fighter(species, hp, attack, fast_power, gain, fast_turns, *charges):
    fast = Move("FAST", "water", fast_power, energy_gain=gain, turns=fast_turns)
    return make_fighter(species, ("normal",), attack, 100, hp, False, fast, charges)


def charge(name, power, cost, *, stages=(0, 0)):
    return Move(name, "water", power, energy_cost=cost, buffs=stages,
                buff_target="self" if stages != (0, 0) else None,
                buff_apply_chance=int(stages != (0, 0)))


class DuelChargePlannerTests(unittest.TestCase):
    def test_two_cheap_charges_beat_two_big_charges(self):
        a = fighter("a", 55, 120, 1, 60, 1, charge("CHEAP", 40, 30), charge("BIG", 60, 55))
        b = fighter("b", 60, 100, 1, 60, 1, charge("REPLY", 55, 30))
        # Turn one leaves B with 59 HP and both actors with 60 energy. Two
        # 32-damage CHEAPs cost 60. The first 36-damage REPLY leaves A at
        # 55 - 1 - 36 = 18. CMP prevents the second REPLY on turn four.
        result = duel(a, b)
        self.assertEqual((result.winner, result.hp_a, result.hp_b, result.turns), ("a", 18, 0, 4))

    def test_cheap_then_fast_kos_sooner_with_more_hp(self):
        a = fighter("a", 120, 120, 17, 45, 1,
                    charge("CHEAP", 58, 30, stages=(2, 2)),
                    charge("BIG", 65, 40, stages=(-4, -4)))
        b = fighter("b", 80, 100, 10, 60, 2, charge("REPLY", 50, 60))
        # B loses 14 + 46 + 20 = 80 HP by turn four. At +2 Defense, the
        # incoming Fast and Charged Attacks deal 5 and 22, leaving A 93 HP.
        # BIG would do 51 but weaken both stats, leaving 42 HP at turn six.
        result = duel(a, b)
        self.assertEqual((result.winner, result.hp_a, result.hp_b, result.turns), ("a", 93, 0, 4))

    def test_mirror_cmp_both_charges_resolve(self):
        attack = charge("FINISH", 100, 35)
        a = fighter("z", 40, 100, 1, 35, 1, attack)
        b = fighter("a", 40, 100, 1, 35, 1, attack)
        # Both start turn two at 39 HP and 35 energy. Each charge does 65.
        for left, right in ((a, b), (b, a)):
            result = duel(left, right)
            self.assertEqual((result.winner, result.hp_a, result.hp_b, result.turns),
                             (None, 0, 0, 2))

    def test_alolan_grimer_wins_with_at_least_reference_hp(self):
        from pathlib import Path
        import json
        from scripts.pvpoke_parity.parity import Catalog, _fighter

        fixture = Path(__file__).resolve().parents[1] / "data/reference/pvpoke_charge_parity_seed11.json"
        pokemon = {p["species_id"]: p for p in json.loads(fixture.read_text())["pokemon"]}
        catalog = Catalog.pinned(source_only=True)
        a, b = (_fighter(catalog, pokemon[p]) for p in ("grimer_alolan", "groudon_shadow"))
        result = duel(a, b)
        self.assertEqual(result.winner, "a")
        self.assertGreaterEqual(result.hp_a, 107)

    def test_case_120_default_reply_preserves_vigoroths_reference_hp(self):
        from itertools import islice

        from research_engine.ordinary_team_battle import run_battle
        from scripts.pvpoke_parity.compare_objective import load_cases
        from scripts.pvpoke_parity.parity import Catalog, _fighter, _research_side

        a, b, shields, reference_hp, _ = next(islice(load_cases(11), 120, None))
        self.assertEqual((a["species_id"], b["species_id"], shields),
                         ("vigoroth_shadow", "gengar_shadow", (0, 0)))
        catalog = Catalog.pinned(source_only=True)
        duel_result = duel(_fighter(catalog, a), _fighter(catalog, b), *shields, trace=True)
        team_result = run_battle(_research_side(catalog, a, shields[0]),
                                 _research_side(catalog, b, shields[1]))
        outcomes = {
            "shield_duel": (duel_result.winner, duel_result.hp_a, duel_result.charges),
            "research_engine": (team_result.winner, team_result.a.current.combatant.hp,
                                tuple(e for e in team_result.events if ":charge:" in e)),
        }
        for engine, (winner, hp, charges) in outcomes.items():
            with self.subTest(engine=engine):
                self.assertEqual(winner, "a")
                self.assertGreaterEqual(hp, reference_hp[0], charges)


class PlannerObjectiveTests(unittest.TestCase):
    def setUp(self):
        from research_engine.charge_planner import Outcome, Resources
        self.resources = Resources
        self.win = Outcome("a", "a", True, Resources(5, 5, 0, 0), Resources(0, 0, 0, 0), 1, 21)

    def test_win_precedes_resources(self):
        from dataclasses import replace
        tie = replace(self.win, winner=None, own=self.resources(100, 100, 2))
        self.assertGreater(self.win.levels(), tie.levels())
        self.assertEqual(self.win.deciding_level(tie), "winner")

    def test_tie_precedes_loss(self):
        from dataclasses import replace
        tie, loss = (replace(self.win, winner=w) for w in (None, "b"))
        self.assertGreater(tie.levels(), loss.levels())

    def test_own_hp_then_energy_precede_speed(self):
        from dataclasses import replace
        faster = replace(self.win, turns=1, own=self.resources(5, 4, 2))
        self.assertGreater(self.win.levels(), faster.levels())
        self.assertEqual(self.win.deciding_level(faster), "own_resources")

    def test_switch_clock_advantage_precedes_opponent_hp(self):
        from dataclasses import replace
        lower_clock = replace(self.win, opponent=self.resources(10, 0, 0, 500))
        self.assertGreater(lower_clock.levels(), self.win.levels())
        self.assertEqual(lower_clock.deciding_level(self.win), "own_resources")

    def test_opponent_resources_precede_speed(self):
        from dataclasses import replace
        less_chip = replace(self.win, turns=1, opponent=self.resources(1, 0, 0))
        self.assertGreater(self.win.levels(), less_chip.levels())
        self.assertEqual(self.win.deciding_level(less_chip), "opponent_resources")

    def test_fewer_turns_break_full_resource_tie(self):
        from dataclasses import replace
        slower = replace(self.win, turns=22)
        self.assertGreater(self.win.levels(), slower.levels())
        self.assertEqual(self.win.deciding_level(slower), "ko_turn")

    def test_identical_state_is_expanded_once(self):
        from research_engine.charge_planner import Decision, maximize

        calls = []
        def advance(state, action):
            calls.append((state, action))
            return Decision("child", ("throw",)) if state == "root" else self.win

        cache = {}
        root = Decision("root", (None, "throw"))
        self.assertIsNone(maximize(root, advance, cache).action)
        self.assertEqual(maximize(root, advance, cache).outcome, self.win)
        self.assertEqual(calls, [("root", None), ("child", "throw"), ("root", "throw")])

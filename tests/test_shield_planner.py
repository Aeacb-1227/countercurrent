"""Per-hit shield planning against PvPoke a8c8179 shield fixtures (baitShields on)."""

import unittest
from itertools import islice
from unittest.mock import patch

from countercurrent import shield_duel as engine
from countercurrent.shield_duel import duel
from research_engine.charge_planner import ShieldReplay
from scripts.pvpoke_parity import compare_objective
from scripts.pvpoke_parity.compare_objective import _replay, _shield_replay, load_cases
from scripts.pvpoke_parity.parity import Catalog, _fighter


def exhaustive_best(a, b, shields):
    """Best objective over every legal player charge, timing and per-hit shield.

    Independent of the planner: a memoized search over the duel turn rule
    against the default opponent, which shields every Charged Attack.
    """
    fighters, memo = (a, b), {}

    def best(state):
        if engine._finished(state, engine.TURN_CAP):
            return engine._result(a, b, state).objective(
                opponent_starting_shields=shields[1]).levels()
        if state not in memo:
            reply = engine._fixed_charge(fighters, state, 1)
            moves = [None]
            if not state.after_charge and not state.pending[0]:
                moves += [move for move in a.charges if move.energy <= state.energy[0]]
            flags = (True, False) if reply is not None and state.shields[0] else (True,)
            memo[state] = max(best(engine._turn(fighters, state, (move, reply), shield=(flag, True)))
                              for move in moves for flag in flags)
        return memo[state]

    return best(engine._DuelState((a.hp, b.hp), (0, 0), ((0, 0), (0, 0)), (0, 0), tuple(shields)))


class ShieldFixtureTests(unittest.TestCase):
    def test_fixtures_hold_1_1_and_2_2_cases_with_recorded_shields(self):
        for seed in (7, 11):
            cases = list(load_cases(seed, shielded=True))
            self.assertEqual(len(cases), 870)
            self.assertEqual({case[2] for case in cases}, {(1, 1), (2, 2)})
            self.assertTrue(all(len(case[4]) == 7 for case in cases))

    def test_duel_replays_every_recorded_charge_and_shield(self):
        catalog = Catalog.pinned(source_only=True)
        for seed in (7, 11):
            same = 0
            for a, b, shields, hp, line in load_cases(seed, shielded=True):
                result = duel(_fighter(catalog, a), _fighter(catalog, b), *shields, plan_for=None,
                              trace=True, _charge_replay=_replay(line), _shield_replay=_shield_replay(line))
                same += (result.hp_a, result.hp_b) == hp
                self.assertEqual(sorted(map(tuple, line[6])),
                                 sorted(result.shield_uses), (seed, a["species_id"], b["species_id"]))
            self.assertEqual(same, 870, seed)

    def test_shield_replay_only_shields_listed_turns(self):
        catalog = Catalog.pinned(source_only=True)
        a, b, shields, _, line = next(load_cases(11, shielded=True))
        left, right = _fighter(catalog, a), _fighter(catalog, b)
        never = (ShieldReplay(10_000, frozenset()), ShieldReplay(10_000, frozenset()))
        result = duel(left, right, *shields, plan_for=None, trace=True, _shield_replay=never)
        self.assertEqual(result.shield_uses, ())
        self.assertEqual((result.shields_a, result.shields_b), shields)


class DuelShieldPlannerTests(unittest.TestCase):
    def test_planner_matches_exhaustive_search_including_shields(self):
        catalog = Catalog.pinned(source_only=True)
        for seed, numbers in ((7, (15, 6, 7, 12, 24, 39, 40, 101, 333, 512, 869)),
                              (11, (795, 639, 657, 5, 32, 37, 75, 83, 84, 400))):
            cases = list(load_cases(seed, shielded=True))
            for number in numbers:
                with self.subTest(seed=seed, case=number):
                    a, b, shields, _, _ = cases[number]
                    left, right = _fighter(catalog, a), _fighter(catalog, b)
                    planned = duel(left, right, *shields).objective(
                        opponent_starting_shields=shields[1]).levels()
                    self.assertEqual(planned, exhaustive_best(left, right, shields))

    def test_planner_can_decline_a_shield(self):
        catalog = Catalog.pinned(source_only=True)
        declined = 0
        for a, b, shields, _, _ in islice(load_cases(11, shielded=True), 0, 120):
            result = duel(_fighter(catalog, a), _fighter(catalog, b), *shields, trace=True)
            hits = sum(1 for _, actor, _ in result.charges if actor == "b")
            used = sum(1 for _, side in result.shield_uses if side == "a")
            declined += used < min(hits, shields[0])
        self.assertGreater(declined, 0)


class TeamShieldPlannerTests(unittest.TestCase):
    def test_seed7_case_835_is_not_worse_than_the_same_opponent_baseline(self):
        case = next(islice(compare_objective.load_cases(7, True), 835, None))
        self.assertEqual((case[0]["species_id"], case[1]["species_id"]), ("dedenne", "gligar"))
        with patch.object(compare_objective, "load_cases", return_value=(case,)):
            row = compare_objective.compare(7, ("research_engine",), "default", shielded=True)
        self.assertEqual(row["reference_replay_differences"], [])
        same = row["engines"]["research_engine"]["same_opponent"]
        self.assertEqual(same["worse"], 0)

    def test_seed11_case_830_double_knockout_replays(self):
        case = next(islice(compare_objective.load_cases(11, True), 830, None))
        with patch.object(compare_objective, "load_cases", return_value=(case,)):
            row = compare_objective.compare(11, ("research_engine",), "matched", shielded=True)
        self.assertEqual(row["reference_replay_differences"], [])
        self.assertEqual(row["engines"]["research_engine"]["worse"], 0)


if __name__ == "__main__":
    unittest.main()

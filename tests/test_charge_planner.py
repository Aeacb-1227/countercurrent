import unittest
from unittest.mock import patch

from countercurrent.shield_duel import duel, make_fighter
from research_engine.battle_state_core import Move
from research_engine.test_whole_battle_charge_planner import assert_team_policy_baselines, soonest_ko


def fighter(species, hp, attack, fast_power, gain, fast_turns, *charges):
    fast = Move("FAST", "water", fast_power, energy_gain=gain, turns=fast_turns)
    return make_fighter(species, ("normal",), attack, 100, hp, False, fast, charges)


def charge(name, power, cost, *, stages=(0, 0)):
    return Move(name, "water", power, energy_cost=cost, buffs=stages,
                buff_target="self" if stages != (0, 0) else None,
                buff_apply_chance=int(stages != (0, 0)))


class DuelChargePlannerTests(unittest.TestCase):
    def assert_duel_baselines(self, a, b, default, shields=(0, 0)):
        self.assertEqual(default.opponent_policy, "default")
        for opponent in ("default", "pvpoke_style_reply"):
            with self.subTest(opponent=opponent):
                planned = default if opponent == "default" else duel(
                    a, b, *shields, opponent_policy=opponent)
                greedy = duel(a, b, *shields, plan_for=None, opponent_policy=opponent)
                with patch("research_engine.charge_planner._objective", soonest_ko):
                    earliest = duel(a, b, *shields, opponent_policy=opponent)
                self.assertEqual(planned.opponent_policy, opponent)
                score = planned.objective(opponent_starting_shields=shields[1]).levels()
                for name, baseline in (("greedy", greedy), ("soonest_ko", earliest)):
                    self.assertGreaterEqual(score, baseline.objective(
                        opponent_starting_shields=shields[1]).levels(), name)

    def test_two_cheap_charges_beat_two_big_charges(self):
        a = fighter("a", 55, 120, 1, 60, 1, charge("CHEAP", 40, 30), charge("BIG", 60, 55))
        b = fighter("b", 60, 100, 1, 60, 1, charge("REPLY", 55, 30))
        # Turn one leaves B with 59 HP and both actors with 60 energy. Two
        # 32-damage CHEAPs cost 60. The first 36-damage REPLY leaves A at
        # 55 - 1 - 36 = 18. CMP prevents the second REPLY on turn four.
        result = duel(a, b)
        self.assertEqual((result.winner, result.hp_a, result.hp_b, result.turns), ("a", 18, 0, 4))
        self.assert_duel_baselines(a, b, result)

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
        self.assert_duel_baselines(a, b, result)

    def test_mirror_cmp_both_charges_resolve(self):
        attack = charge("FINISH", 100, 35)
        a = fighter("z", 40, 100, 1, 35, 1, attack)
        b = fighter("a", 40, 100, 1, 35, 1, attack)
        # Both start turn two at 39 HP and 35 energy. Each charge does 65.
        for left, right in ((a, b), (b, a)):
            result = duel(left, right)
            self.assertEqual((result.winner, result.hp_a, result.hp_b, result.turns),
                             (None, 0, 0, 2))
            self.assert_duel_baselines(left, right, result)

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
        self.assert_duel_baselines(a, b, result)

    def test_case_120_recorded_reply_preserves_vigoroths_reference_hp(self):
        from itertools import islice

        from research_engine.ordinary_team_battle import run_battle
        from scripts.pvpoke_parity.compare_objective import _replay, load_cases
        from scripts.pvpoke_parity.parity import Catalog, _fighter, _research_side

        a, b, shields, reference_hp, line = next(islice(load_cases(11), 120, None))
        self.assertEqual((a["species_id"], b["species_id"], shields),
                         ("vigoroth_shadow", "gengar_shadow", (0, 0)))
        catalog = Catalog.pinned(source_only=True)
        replay = (None, _replay(line)[1])
        self.assertEqual(reference_hp, (115, 0))
        left, right = _fighter(catalog, a), _fighter(catalog, b)
        duel_result = duel(left, right, *shields, trace=True, _charge_replay=replay)
        teams = (_research_side(catalog, a, shields[0]), _research_side(catalog, b, shields[1]))
        team_result = run_battle(*teams, _lead_charge_replay=replay)
        outcomes = {
            "shield_duel": (duel_result.winner, duel_result.hp_a, duel_result.charges),
            "research_engine": (team_result.winner, team_result.a.current.combatant.hp,
                                tuple(e for e in team_result.events if ":charge:" in e)),
        }
        for engine, (winner, hp, charges) in outcomes.items():
            with self.subTest(engine=engine):
                self.assertEqual(winner, "a")
                self.assertGreaterEqual(hp, reference_hp[0], charges)

    def test_case_120_default_is_an_opponent_divergence_on_turn_13(self):
        from itertools import islice
        from scripts.pvpoke_parity import compare_objective

        case = next(islice(compare_objective.load_cases(11), 120, None))
        with patch.object(compare_objective, "load_cases", return_value=(case,)):
            report = compare_objective.compare(11, ("shield_duel", "research_engine"), "default")
        self.assertEqual(report["reference_replay_differences"], [])
        for engine, row in report["engines"].items():
            with self.subTest(engine=engine):
                self.assertEqual(row.get("opponent_divergence", 0), 1)
                self.assertEqual(report["opponent_policy"], "default")
                self.assertEqual([row[key] for key in ("identical", "better", "equal", "worse")],
                                 [0, 0, 0, 0])
                self.assertEqual(row["differing_cases"], [])
                self.assertEqual(row["winner_floor_violations"], [])
                divergence, = row["opponent_divergences"]
                self.assertEqual(divergence["comparison"], "opponent_divergence")
                self.assertEqual(divergence["divergence_turn"], 13)
                self.assertEqual(divergence["planner_opponent_charge"], "SHADOW_PUNCH")
                self.assertIsNone(divergence["pvpoke_opponent_charge"])
                grade = "worse" if engine == "shield_duel" else "equal"
                self.assertEqual(divergence["comparison_if_graded"], grade)
                self.assertEqual(row["divergent_would_grade"],
                                 {key: int(key == grade) for key in ("better", "equal", "worse")})

    def test_recorded_matchup_plans_at_least_as_well_as_both_baselines(self):
        from itertools import islice

        from research_engine.ordinary_team_battle import run_battle
        from scripts.pvpoke_parity.compare_objective import load_cases
        from scripts.pvpoke_parity.parity import Catalog, _fighter, _research_side

        a, b, shields, _, _ = next(islice(load_cases(11), 120, None))
        catalog = Catalog.pinned(source_only=True)
        left, right = _fighter(catalog, a), _fighter(catalog, b)
        self.assert_duel_baselines(left, right, duel(left, right, *shields), shields)
        teams = (_research_side(catalog, a, shields[0]), _research_side(catalog, b, shields[1]))
        assert_team_policy_baselines(self, *teams, run_battle(*teams))


def exhaustive_duel_best(a, b, shields):
    """Best objective over every legal player charge choice and timing.

    Independent of the planner: a memoized search over the duel turn rule
    against the default opponent. Shields are automatic in shield_duel.
    """
    from countercurrent import shield_duel as engine

    fighters, memo = (a, b), {}

    def best(state):
        if engine._finished(state, engine.TURN_CAP):
            return engine._result(a, b, state).objective(
                opponent_starting_shields=shields[1]).levels()
        if state not in memo:
            reply = engine._fixed_charge(fighters, state, 1)
            options = [None]
            if not state.after_charge and not state.pending[0]:
                options += [move for move in a.charges if move.energy <= state.energy[0]]
            memo[state] = max(best(engine._turn(fighters, state, (move, reply))) for move in options)
        return memo[state]

    return best(engine._DuelState((a.hp, b.hp), (0, 0), ((0, 0), (0, 0)), (0, 0), tuple(shields)))


class DefaultOpponentOptimalityTests(unittest.TestCase):
    def test_seed11_pvpoke_better_duels_are_optimal_against_the_default_opponent(self):
        from scripts.pvpoke_parity.compare_objective import load_cases
        from scripts.pvpoke_parity.parity import Catalog, _fighter

        catalog = Catalog.pinned(source_only=True)
        cases = list(load_cases(11))
        for number in (148, 246, 256, 366, 380):
            with self.subTest(case=number):
                a, b, shields, _, _ = cases[number]
                left, right = _fighter(catalog, a), _fighter(catalog, b)
                planned = duel(left, right, *shields).objective(
                    opponent_starting_shields=shields[1]).levels()
                self.assertEqual(planned, exhaustive_duel_best(left, right, shields))

    def test_same_opponent_baseline_grades_every_case(self):
        from itertools import islice
        from scripts.pvpoke_parity import compare_objective

        for policy, number, engine in (("default", 18, "research_engine"),
                                       ("default", 94, "research_engine"),
                                       ("default", 366, "shield_duel"),
                                       ("pvpoke_style_reply", 30, "research_engine")):
            with self.subTest(policy=policy, case=number):
                case = next(islice(compare_objective.load_cases(11), number, None))
                with patch.object(compare_objective, "load_cases", return_value=(case,)):
                    row = compare_objective.compare(11, (engine,), "default", policy)["engines"][engine]
                same = row["same_opponent"]
                self.assertEqual(same["better"] + same["equal"] + same["worse"], 1)
                self.assertEqual(same["worse"], 0)
                self.assertEqual(same["worse_cases"], [])


class OpponentDivergenceTests(unittest.TestCase):
    def assert_seed11_case_is_comparable(self, case_number, engine, species):
        from itertools import islice
        from scripts.pvpoke_parity import compare_objective

        case = next(islice(compare_objective.load_cases(11), case_number, None))
        self.assertEqual(tuple(row["species_id"] for row in case[:2]), species)
        with patch.object(compare_objective, "load_cases", return_value=(case,)):
            report = compare_objective.compare(11, (engine,), "default")
        self.assertEqual(report["opponent_policy"], "default")
        self.assertEqual(report["reference_replay_differences"], [])
        row = report["engines"][engine]
        self.assertEqual(row["opponent_divergence"], 0)
        self.assertEqual(row["opponent_divergences"], [])
        self.assertEqual(sum(row[key] for key in ("identical", "better", "equal", "worse")), 1)

    def test_seed11_case_366_sneasel_delcatty_is_comparable(self):
        self.assert_seed11_case_is_comparable(366, "shield_duel", ("sneasel", "delcatty"))

    def test_seed11_case_380_binacle_shadow_prinplup_is_comparable(self):
        self.assert_seed11_case_is_comparable(380, "shield_duel", ("binacle", "prinplup_shadow"))

    def test_seed11_case_94_grimer_celesteela_is_comparable(self):
        self.assert_seed11_case_is_comparable(94, "research_engine", ("grimer_alolan", "celesteela"))

    def test_player_charge_difference_on_the_same_turn_takes_precedence(self):
        from scripts.pvpoke_parity.compare_objective import _first_opponent_divergence

        self.assertIsNone(_first_opponent_divergence(
            ((5, "b", "KO"),), ((5, "a", "HIT"),)))

    def test_does_not_attribute_later_differences_after_player_deviates(self):
        from scripts.pvpoke_parity.compare_objective import _first_opponent_divergence

        self.assertIsNone(_first_opponent_divergence(
            ((5, "a", "EARLY"), (6, "b", "REPLY")), ((6, "a", "HIT"),)))

    def test_identical_player_charge_allows_an_opponent_difference_on_the_same_turn(self):
        from scripts.pvpoke_parity.compare_objective import _first_opponent_divergence

        self.assertEqual(_first_opponent_divergence(
            ((5, "a", "HIT"), (5, "b", "REPLY")), ((5, "a", "HIT"),)),
            (5, "REPLY", None))

    def test_earlier_player_shield_difference_blocks_opponent_divergence(self):
        from scripts.pvpoke_parity.compare_objective import _first_opponent_divergence

        ours = ((3, "b", "HIT"), (5, "b", "REPLY"))
        recorded = ((3, "b", "HIT"),)
        self.assertIsNone(_first_opponent_divergence(
            ours, recorded, ours_shields=((3, "a"),), reference_shields=()))
        self.assertEqual(_first_opponent_divergence(
            ours, recorded, ours_shields=((3, "a"),)), (5, "REPLY", None))

    def test_recorded_opponent_shield_can_be_the_first_difference(self):
        from scripts.pvpoke_parity.compare_objective import _first_opponent_divergence

        charges = ((5, "a", "HIT"),)
        self.assertEqual(_first_opponent_divergence(
            charges, charges, ours_shields=((5, "b"),), reference_shields=()),
            (5, None, None))

    def test_pvpoke_style_reply_is_an_explicit_opponent_policy(self):
        from countercurrent.experiments import DEFAULT_OWN_POLICIES, POLICIES, policy_names

        name = "pvpoke_style_reply"
        self.assertEqual(policy_names([name]), [name])
        self.assertEqual(POLICIES[name].charge, name)
        self.assertNotIn(name, DEFAULT_OWN_POLICIES)
        with self.assertRaisesRegex(ValueError, "opponent policy"):
            policy_names([name], own=True)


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

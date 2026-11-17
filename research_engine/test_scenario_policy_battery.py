import unittest

from meta_response_model import MoveResolution, OpponentTeamScenario, parse_pokemon_token
from scenario_policy_battery import (
    IncompleteBattery, Policy, build_team_battery, policies,
)


class FakeModel:
    def __init__(self, rows):
        self.rows = rows

    def opponent_team_scenarios(self, *, min_team_games=0, limit=None, gamemaster=None):
        rows = tuple(r for r in self.rows if r.games >= min_team_games)
        return rows if limit is None else rows[:limit]


def row(name, back=("b", "c"), weight=.2, resolved=True):
    good = MoveResolution("a", "F", ("C1", "C2"), "unique")
    bad = MoveResolution("a", None, (), "unresolved")
    return OpponentTeamScenario(
        name, parse_pokemon_token("a F/C1/C2"),
        tuple(parse_pokemon_token(f"{x} F/C1/C2") for x in back),
        weight, 20, 500, "fixture", False, good if resolved else bad,
        (good, good),
    )


class BatteryTests(unittest.TestCase):
    def setUp(self):
        self.ps = (Policy("outcome_tree", "cheap", "throw_ready", "stay", False, "a"),
                   Policy("outcome_tree", "expensive", "overfarm_one", "catch", True, "b"))

    def test_backline_orders_and_weights_preserved(self):
        cases, audit = build_team_battery(FakeModel((row("one"),)), gamemaster={}, policy_set=self.ps)
        self.assertEqual(len(cases), 4)
        self.assertEqual({c.backline_order for c in cases}, {("b", "c"), ("c", "b")})
        self.assertEqual({c.opponent_lead for c in cases}, {"a"})
        self.assertAlmostEqual(audit.generated_weight, .2)
        self.assertAlmostEqual(cases[0].weight, .05)

    def test_same_species_backline_is_not_double_counted(self):
        cases, audit = build_team_battery(FakeModel((row("one", ("b", "b")),)),
                                          gamemaster={}, policy_set=self.ps)
        self.assertEqual(len(cases), 2)
        self.assertAlmostEqual(audit.generated_weight, .2)

    def test_same_species_distinct_movesets_still_get_both_orders(self):
        r = row("two", ("b", "b"))
        r = __import__("dataclasses").replace(r, backline=(
            parse_pokemon_token("b F/C1/C2"), parse_pokemon_token("b F/C1/C3")))
        cases, audit = build_team_battery(FakeModel((r,)), gamemaster={}, policy_set=self.ps)
        self.assertEqual(len(cases), 4)
        self.assertEqual({c.backline_indices for c in cases}, {(0, 1), (1, 0)})
        self.assertAlmostEqual(audit.generated_weight, .2)

    def test_unresolved_and_limited_cases_fail_closed(self):
        with self.assertRaises(IncompleteBattery):
            build_team_battery(FakeModel((row("bad", resolved=False),)),
                               gamemaster={}, policy_set=self.ps)
        model = FakeModel((row("one"), row("two")))
        with self.assertRaises(IncompleteBattery):
            build_team_battery(model, gamemaster={}, limit=1, policy_set=self.ps)
        cases, audit = build_team_battery(model, gamemaster={}, limit=1,
                                          policy_set=self.ps, require_complete=False)
        self.assertTrue(audit.truncated)
        self.assertEqual(len(cases), 4)

    def test_policy_undercharge_must_not_be_truthy_string(self):
        from dataclasses import replace
        for bad in ("false", "true", 0, 1, None, [], 0.5):
            with self.subTest(value=bad):
                with self.assertRaisesRegex(ValueError, "explicit boolean"):
                    replace(self.ps[0], undercharge=bad)
        with self.assertRaisesRegex(ValueError, "branch selection"):
            policies(undercharge="false")

    def test_battery_rejects_negative_nonfinite_and_boolean_weights(self):
        from dataclasses import replace
        for invalid in (-.01, float("nan"), float("inf"), True):
            with self.subTest(weight=invalid):
                model=FakeModel((row("valid",weight=.6),
                                 replace(row("bad"),weight=invalid)))
                with self.assertRaisesRegex(IncompleteBattery,"weights"):
                    build_team_battery(model,gamemaster={},policy_set=self.ps)
        cases,audit=build_team_battery(
            FakeModel((row("positive",weight=.3),row("zero",weight=0))),
            gamemaster={},policy_set=self.ps)
        self.assertEqual(len(cases),8)
        self.assertAlmostEqual(audit.generated_weight,.3)

    def test_battery_refuses_ambiguous_count_inputs(self):
        model=FakeModel((row("a"),))
        for bad in (True, 1.5, "3", -1):
            with self.subTest(value=bad):
                with self.assertRaises(ValueError):
                    build_team_battery(model,gamemaster={},
                                       policy_set=self.ps,min_team_games=bad)
                with self.assertRaises(ValueError):
                    build_team_battery(model,gamemaster={},
                                       policy_set=self.ps,limit=bad)

    def test_policy_branches_are_explicit_and_no_duplicates(self):
        ps = policies()
        self.assertEqual(len(ps), len(set(ps)))
        self.assertIn("sacrifice", {p.switch for p in ps})
        self.assertEqual({p.cmp_tie for p in ps}, {"a", "b"})
        with self.assertRaises(ValueError):
            build_team_battery(FakeModel((row("one"),)), gamemaster={},
                               policy_set=(self.ps[0], self.ps[0]))
        with self.assertRaises(IncompleteBattery):
            build_team_battery(FakeModel(()), gamemaster={}, policy_set=self.ps)


if __name__ == "__main__":
    unittest.main()
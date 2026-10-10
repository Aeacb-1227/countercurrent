import copy
import unittest
from dataclasses import replace

from battle_state_core import Combatant, Move
from ordinary_team_battle import Member, SideState
from recorded_action_replay import TurnAction, TurnFrame
from replay_initial_state_ensemble import (
    InitialOption, MemberAxis, iv_level_option, run_initial_state_ensemble,
)


FAST = Move("FAST", "normal", 5, energy_gain=10, turns=2)
CHARGE = Move("CHARGE", "normal", 60, energy_cost=30)


def side(prefix, energy=0, *, shields=0):
    members = []
    for i in range(3):
        c = Combatant(prefix + str(i), ("normal",), 115., 110.,
                      300, 300, energy=energy if i == 0 else 0)
        members.append(Member(c, FAST, (CHARGE,)))
    return SideState(tuple(members), shields=shields)


def footage():
    # Synthetic test-only evidence. Never claim this to be licensed real footage.
    return {
        "schema_version": 1,
        "case_id": "start-state-correlated-options",
        "mechanic_case": "charge_vs_fast_ko",
        "observed_date": "2026-10-10",
        "format_id": "great-mega",
        "source": {
            "kind": "synthetic",
            "reference": "local-ensemble-unit-test",
            "media_sha256": "a" * 64,
            "permission_scope": "synthetic_test",
            "reviewer_ids": [],
            "review_status": "synthetic_test_only",
        },
        "observations": [{
            "checkpoint_index": 0, "turn": 0, "phase": "ready",
            "frame_time_ms": 0, "side": "a", "kind": "energy_range",
            "value": {"min": 30, "max": 30}, "basis": "synthetic_fixture",
        }],
    }


def recorded():
    return (TurnFrame(0, TurnAction("charge", move_id="CHARGE"),
                      TurnAction("fast")),)


def option(template, energy, label, *, basis="unverified_scenario"):
    return InitialOption(label, replace(template, energy=energy),
                         basis, "hypothetical-unit-test-reference")


def axis(*energies, base=None):
    p = base or side("a")
    return MemberAxis("a", 0, tuple(
        option(p.current.combatant, e, "energy-" + str(e))
        for e in energies
    ))


class ReplayInitialStateEnsembleTests(unittest.TestCase):
    def test_match_vs_contradiction_is_not_a_probability(self):
        a, b = side("a"), side("b")
        report = run_initial_state_ensemble(
            a, b, recorded(), footage(), (axis(30, 40, base=a),))
        self.assertEqual(report["total_caller_supplied_hypotheses"], 2)
        self.assertEqual(report["matched_hypotheses"], 1)
        self.assertEqual(report["contradicted_hypotheses"], 1)
        self.assertEqual(report["simulation_error_hypotheses"], 0)
        self.assertEqual(report["classification"], "mixed_or_partially_unevaluable")
        self.assertEqual(
            [x["result"] for x in report["branches"]],
            ["consistent_with_provided_observations_only",
             "contradicts_one_or_more_provided_observations"])
        self.assertFalse(report["match_fraction_is_a_win_probability"])
        self.assertFalse(report["hypotheses_exhaust_all_real_opponent_ivs_levels_energy"])
        self.assertFalse(report["independently_certified_real_game_parity"])
        self.assertFalse(report["eligible_for_strategic_ranking"])


    def test_ensemble_replays_observed_cast_not_just_equipped_move(self):
        a, b = side("a"), side("b")
        annotated = footage()
        annotated["observations"].append({
            "checkpoint_index": 2, "turn": 0, "phase": "after_charged",
            "frame_time_ms": 500, "side": "a",
            "kind": "revealed_charged_move", "value": "CHARGE",
            "basis": "synthetic_fixture",
        })
        results = run_initial_state_ensemble(
            a, b, recorded(), annotated, (axis(30, base=a),))
        self.assertEqual(results["matched_hypotheses"], 1)
        # A move cannot pass simply because the user wrote it in the
        # footage annotations or because it is on the equipped loadout.
        annotated["observations"][-1]["value"] = "NEVER_CAST"
        results = run_initial_state_ensemble(
            a, b, recorded(), annotated, (axis(30, base=a),))
        self.assertEqual(results["contradicted_hypotheses"], 1)

    def test_illegal_action_in_branch_is_not_discarded_as_inconsistent_evidence(self):
        a, b = side("a"), side("b")
        report = run_initial_state_ensemble(
            a, b, recorded(), footage(), (axis(10, 30, base=a),))
        self.assertEqual(report["simulation_error_hypotheses"], 1)
        self.assertEqual(report["matched_hypotheses"], 1)
        self.assertEqual(report["contradicted_hypotheses"], 0)
        error = report["branches"][0]
        self.assertEqual(error["result"],
                         "replay_execution_error_not_evidence_contradiction")
        self.assertIn("lacks energy", error["error_message"])
        self.assertFalse(error["eligible_for_strategic_ranking"])
        self.assertNotIn("estimated_win_probability", report)

    def test_every_option_misses_observation_but_still_no_hidden_IV_proof(self):
        a, b = side("a"), side("b")
        report = run_initial_state_ensemble(
            a, b, recorded(), footage(), (axis(40, 50, base=a),))
        self.assertEqual(report["classification"], "none_consistent_with_evidence")
        self.assertEqual(report["contradicted_hypotheses"], 2)
        self.assertFalse(report["actual_hidden_ivs_independently_verified"])

    def test_multiple_axes_cartesian_not_silent_pruning(self):
        a, b = side("a"), side("b")
        opts = (
            axis(30, 40, base=a),
            MemberAxis("b", 0, (
                option(b.current.combatant, 0, "bzero"),
                option(b.current.combatant, 10, "bten"),
            )),
        )
        report = run_initial_state_ensemble(a, b, recorded(), footage(), opts)
        self.assertEqual(report["total_caller_supplied_hypotheses"], 4)
        self.assertEqual(report["matched_hypotheses"], 2)
        self.assertEqual(report["contradicted_hypotheses"], 2)
        self.assertEqual(len({x["initial_state_digest_sha256"]
                              for x in report["branches"]}), 4)

    def test_duplicate_axis_malformed_members_and_branch_bound_fail_closed(self):
        a, b = side("a"), side("b")
        one = axis(30, 40, base=a)
        with self.assertRaisesRegex(ValueError, "only one correlated"):
            run_initial_state_ensemble(a, b, recorded(), footage(), (one, one))
        with self.assertRaisesRegex(ValueError, "exceeds safety budget"):
            independent = MemberAxis("b", 0, (
                option(b.current.combatant, 0, "other-0"),
                option(b.current.combatant, 10, "other-10"),
            ))
            run_initial_state_ensemble(a, b, recorded(), footage(),
                                       (one, independent), max_branches=1)
        for count in (0, True, 129):
            with self.subTest(count=count), self.assertRaises(ValueError):
                run_initial_state_ensemble(a, b, recorded(), footage(),
                                           (one,), max_branches=count)
        wrongly_named = replace(a.current.combatant, species_id="unseen-third")
        alternative = InitialOption("wrong", wrongly_named,
                                    "unverified_scenario", "test")
        with self.assertRaisesRegex(ValueError, "Cannot replace species"):
            run_initial_state_ensemble(a, b, recorded(), footage(),
                                       (MemberAxis("a", 0, (alternative,)),))

    def test_options_preserve_source_integrity_and_must_be_explicit(self):
        a, b = side("a"), side("b")
        with self.assertRaisesRegex(ValueError, "1..6"):
            run_initial_state_ensemble(a, b, recorded(), footage(), ())
        with self.assertRaises(ValueError):
            InitialOption("a", a.current.combatant,
                          "imaginary_authentication", "test")
        with self.assertRaises(ValueError):
            MemberAxis("a", 0, (option(a.current.combatant, 0, "same"),) * 2)
        with self.assertRaises(ValueError):
            MemberAxis("b", True, (option(b.current.combatant, 0, "one"),))
        with self.assertRaises(ValueError):
            run_initial_state_ensemble(a, b, recorded(), footage(),
                                       (axis(30, base=a),), chance_seed=True)

    def test_exact_iv_level_builder_keeps_correlated_pokemon_stats(self):
        import sys
        from pathlib import Path
        root = str(Path(__file__).resolve().parent.parent)
        if root not in sys.path:
            sys.path.insert(0, root)
        from countercurrent.catalog import Catalog, load_reference_cpm, battle_stats
        catalog = Catalog.pinned()
        cpms = load_reference_cpm()
        p = catalog.species["dunsparce"]
        before = Combatant("dunsparce", ("normal", "none"), 100., 100.,
                           100, 100, energy=0)
        stats = battle_stats(p, (2, 12, 13), 25.0, cpms)
        self.assertLessEqual(stats.cp, 1500)
        opt = iv_level_option(
            catalog, cpms, before,
            label="iv-hypothesis", ivs=(2, 12, 13),
            level=25.0, energy=20, hp_remaining=stats.hp,
            cp_cap=1500, evidence_ref="claimed-capture-screen",
        )
        self.assertEqual(opt.basis, "explicit_iv_level_claim")
        self.assertEqual(opt.combatant.max_hp, stats.hp)
        self.assertAlmostEqual(opt.combatant.attack, stats.attack)
        self.assertAlmostEqual(opt.combatant.defense, stats.defense)
        self.assertEqual(opt.combatant.energy, 20)
        for overrides in (
            {"ivs": (2, 12, 20)},
            {"energy": -1},
            {"level": -1},
            {"hp_remaining": stats.hp + 1},
            {"cp_cap": 10},
        ):
            kw = dict(label="iv-hypothesis", ivs=(2, 12, 13), level=25.0,
                      energy=20, hp_remaining=stats.hp, cp_cap=1500,
                      evidence_ref="claimed-source")
            kw.update(overrides)
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                iv_level_option(catalog, cpms, before, **kw)

    def test_all_branches_error_does_not_pass_as_a_game_match(self):
        a, b = side("a"), side("b")
        report = run_initial_state_ensemble(
            a, b, recorded(), footage(), (axis(0, 10, base=a),))
        self.assertEqual(report["classification"], "unevaluable_all_branches_failed")
        self.assertEqual(report["simulation_error_hypotheses"], 2)
        self.assertEqual(report["matched_hypotheses"], 0)
        self.assertEqual(report["contradicted_hypotheses"], 0)


if __name__ == "__main__":
    unittest.main()

"""Regression tests for source-only, non-omniscient strategy intelligence."""
import unittest
from types import SimpleNamespace

from countercurrent.strategy_intelligence import (
    SCHEMA_VERSION, analyze_complete_team_strategy, bait_credibility,
    charge_timing_windows, post_charge_switch_window, strategy_library,
)


class StrategyIntelligenceTests(unittest.TestCase):
    def setUp(self):
        self.catalog = SimpleNamespace(
            species={
                sid: {"speciesId":sid,"fastMoves":["FAST"],
                      "chargedMoves":["CHEAP","NUKE"]}
                for sid in ("test_a","test_b","test_c")
            },
            moves={
                "FAST":{"moveId":"FAST","type":"normal","power":4,
                        "energyGain":9,"turns":2},
                "CHEAP":{"moveId":"CHEAP","type":"normal","power":45,"energy":35},
                "NUKE":{"moveId":"NUKE","type":"normal","power":120,"energy":55},
            },
        )
        self.team = [SimpleNamespace(species_id=sid,fast_move="FAST",
                       charged_moves=("CHEAP","NUKE"))
                     for sid in ("test_a","test_b","test_c")]

    def test_library_is_persistent_research_not_win_rate(self):
        kb=strategy_library()
        self.assertEqual(kb["schema_version"],SCHEMA_VERSION)
        ids={row["id"] for row in kb["strategies"]}
        self.assertTrue({"charge_timing","bait_nuke","automatic_bait",
                         "post_charge_swap","blind_default_moveset","abb_lure",
                         "shield_piercing_debuff_value","self_debuff_and_switch_reset"} <= ids)
        self.assertFalse(kb["uses_private_battles"])
        self.assertFalse(kb["validated_high_elo_win_rates"])
        for rule in kb["strategies"]:
            self.assertTrue(rule["source"].startswith("https://"))
            self.assertIn(rule["verdict"],{"conditional_good","conditional_high_variance",
                           "reliable_mechanical_skill","common_failure"})

    def test_timing_identifies_energy_and_actual_phase_not_blanket_best_move(self):
        # Energy 9 x 5 Mud-Shot-like attacks = 45 energy, 10 turns.
        diag=charge_timing_windows(2,9,40,3)
        self.assertEqual(diag["first_ready_own_fast_moves"],5)
        self.assertEqual(diag["candidates"][0]["completed_own_fast_moves"],5)
        self.assertEqual(diag["candidates"][0]["energy_before_throw"],45)
        self.assertEqual(diag["candidates"][0]["opponent_fast_turns_until_next_completion"],2)
        # 7 completed attacks = 14 turns; one turn before a 3T opposing completion.
        self.assertIn(7,[x["completed_own_fast_moves"] for x in diag["candidates"]])
        self.assertFalse(diag["timing_claim_verified"])
        self.assertTrue(diag["better_phase_does_not_guarantee_best_action"])
        self.assertEqual(diag["opponent_phase_basis"],"assumed_synchronized_start")
        shifted=charge_timing_windows(2,9,40,3,opponent_phase_turns=1)
        self.assertEqual(shifted["opponent_phase_basis"],"explicit_observed_phase")
        self.assertNotEqual(shifted["candidates"][0]["opponent_fast_turns_until_next_completion"],
                            diag["candidates"][0]["opponent_fast_turns_until_next_completion"])

    def test_no_hypothetical_bait_before_nuke_energy(self):
        early=bait_credibility(35,35,55,opponent_shields=2)
        self.assertEqual(early["status"],"nuke_not_yet_energy_credible")
        self.assertFalse(early["nuke_can_be_thrown"])
        self.assertIsNone(early["opponent_shield_probability"])
        late=bait_credibility(55,35,55,target_hp=80,
                              expected_nuke_damage=90,opponent_shields=1)
        self.assertEqual(late["status"],"lethal_nuke_possible")
        self.assertTrue(late["opponent_may_call_bait"])
        self.assertEqual(bait_credibility(55,35,55,opponent_shields=0)["status"],
                         "no_shields_to_bait")
        with self.assertRaises(ValueError):
            bait_credibility(55,55,35)

    def test_valid_source_without_ordinary_energy_is_explicitly_unknown(self):
        # Source-declared exotic/unsupported attacks must never crash team
        # evaluation or be assigned a fabricated timing advantage.
        self.catalog.moves["FAST"] = {
            "moveId":"FAST","type":"normal","power":0,"turns":2,
            "energyGain":0}
        report=analyze_complete_team_strategy(self.catalog,self.team)
        self.assertEqual(report["status"],
                         "whole_team_source_strategy_diagnostics_partial_unknown")
        self.assertEqual(len(report["members"]),3)
        for member in report["members"]:
            self.assertEqual(member["status"],"unsupported_ordinary_energy_route")
            self.assertIsNone(member["charged_moves"][0]["timing_windows_by_opposing_fast_duration"])
        self.assertIsNone(report["recommendation_or_win_probability"])

    def test_switch_clock_requires_real_time_not_pvp_turns(self):
        self.assertEqual(post_charge_switch_window(2.0)["status"],
                         "unknown_without_real_elapsed_time")
        ready=post_charge_switch_window(2.0,charge_sequence_elapsed_seconds=3.0)
        self.assertEqual(ready["status"],"clock_ready")
        self.assertEqual(ready["post_charged_sequence_swap_turn_cost"],0)
        blocked=post_charge_switch_window(6,charge_sequence_elapsed_seconds=3.0)
        self.assertEqual(blocked["status"],"clock_not_ready")
        self.assertEqual(blocked["remaining_seconds_after_sequence"],3)
        with self.assertRaises(ValueError):
            post_charge_switch_window(-1,charge_sequence_elapsed_seconds=2)

    def test_strategy_metadata_is_derived_from_three_exact_sets(self):
        report=analyze_complete_team_strategy(self.catalog,self.team)
        self.assertEqual(report["status"],"whole_team_source_strategy_diagnostics_unranked")
        self.assertEqual(report["team_order"],["test_a","test_b","test_c"])
        self.assertEqual(len(report["members"]),3)
        p=report["members"][0]
        self.assertEqual(p["fast_energy_gain"],9)
        self.assertEqual(p["potential_bait_pairs"][0]["minimum_energy_to_represent_higher_cost_move"],55)
        self.assertEqual(p["charged_moves"][0]["first_ready_own_fast_moves"],4)
        self.assertEqual(p["charged_moves"][1]["first_ready_own_fast_moves"],7)
        self.assertEqual(set(p["charged_moves"][0]["timing_windows_by_opposing_fast_duration"]),set("12345"))
        self.assertIsNone(report["opponent_shield_probabilities"])
        self.assertIsNone(report["recommendation_or_win_probability"])
        self.assertTrue(report["whole_team_stress_cases"])
        bad=list(self.team)
        bad[2]=SimpleNamespace(species_id="test_c",fast_move="FAST",
                               charged_moves=("CHEAP","NOT_A_REAL_MOVE"))
        with self.assertRaises(ValueError):
            analyze_complete_team_strategy(self.catalog,bad)
        with self.assertRaises(ValueError):
            analyze_complete_team_strategy(self.catalog,bad[:2])


if __name__ == "__main__":
    unittest.main()

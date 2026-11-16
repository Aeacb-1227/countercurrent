import unittest
from dataclasses import asdict
from pathlib import Path

from countercurrent.shield_duel import duel, fight_three, make_fighter
from research_engine.battle_state_core import Move


class TimingBoundaryReviewTests(unittest.TestCase):
    def test_prediction_discloses_owner_measured_defaults_and_open_issue(self):
        from countercurrent.laic_field import render_prediction
        text = render_prediction({'ranked': [], 'sources': [], 'notes': []})
        self.assertIn('10.0 s per Charged Attack', text)
        self.assertIn('3.5 s per actual form change', text)
        self.assertIn('owner-MEASURED, not official', text)
        self.assertIn('issue #119', text)
        self.assertNotIn('durations remain', text)
        self.assertNotIn('unmeasured', text)

    def pair(self, charge_turns):
        fast = Move("TEST_FAST", "normal", 1, energy_gain=1, turns=5)
        charged = Move("TEST_CHARGE", "normal", 10, energy_cost=35, turns=charge_turns)
        return (
            make_fighter("test_a", ("normal",), 100, 100, 100, False, fast, (charged,)),
            make_fighter("test_b", ("normal",), 90, 100, 100, False, fast, (charged,)),
        )

    def assert_measured(self, timing):
        self.assertEqual(timing["model"], "owner_measured_shared_animation_clock")
        self.assertEqual(timing["charged_animation_duration_ms"], 10000)
        self.assertEqual(timing["form_change_animation_duration_ms"], 3500)
        self.assertEqual(timing["duration_evidence_label"], "MEASURED")
        self.assertEqual(len(timing["measurement_sources"]), 2)
        self.assertEqual(timing["mechanics_basis"], "owner_confirmed_R5_addendum")
        self.assertFalse(timing["live_timing_verified"])
        self.assertEqual(timing["blocking_issue"],
                         "https://github.com/Aeacb-1227/countercurrent/issues/119")

    def test_r5_one_and_two_source_charge_turns_do_not_certify_animation_time(self):
        for turns in (1, 2):
            with self.subTest(turns=turns):
                a, b = self.pair(turns)
                result = duel(a, b, turn_cap=1, start_energy_a=35)
                self.assertEqual(result.charged_throws_a, ("TEST_CHARGE",))
                self.assert_measured(asdict(result)["timing"])

    def test_r5_forced_sequence_preserves_the_same_unmeasured_timing_boundary(self):
        a, b = self.pair(1)
        result = fight_three((a,) * 3, (b,) * 3, 0, 0, turn_cap=1)
        self.assert_measured(result["timing"])

    def test_r5_grounding_does_not_equate_source_turns_with_the_live_animation(self):
        root = Path(__file__).resolve().parent.parent
        text = (root / "docs/GROUNDED_AND_MODELED.md").read_text()
        self.assertNotIn("Charged Attack\n  length follows `turns`", text)
        self.assertTrue("MEASURED, not official" in text,
                        "The source timing fields must not be described as measured animation lengths")


if __name__ == "__main__":
    unittest.main()

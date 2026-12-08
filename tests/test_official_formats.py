import io
import json
import unittest
from contextlib import redirect_stdout
from datetime import datetime

from countercurrent.official_formats import (
    OFFICIAL_SOURCE, SCHEDULE, format_window, main,
    verify_rotation_integrity,
)


def at(s):
    return datetime.fromisoformat(s)


class OfficialFormatsTests(unittest.TestCase):
    def test_entire_curated_schedule_has_no_undeclared_gaps(self):
        audit = verify_rotation_integrity()
        self.assertEqual(audit["windows"], 12)
        self.assertTrue(audit["historical_date_boundaries_consistent"])
        self.assertFalse(audit["real_time_in_game_verified"])
        self.assertEqual(SCHEDULE[0].start, at("2026-09-08T20:00:00+00:00"))
        self.assertEqual(SCHEDULE[-1].end, at("2026-12-01T21:00:00+00:00"))
        for a, b in zip(SCHEDULE, SCHEDULE[1:]):
            self.assertEqual(a.end, b.start)

    def test_october_tenth_official_great_mega_trio(self):
        state = format_window(at("2026-10-10T15:45:00-04:00"))
        self.assertEqual([x["format_id"] for x in state["formats"]],
                         ["great_mega", "ultra_mega", "master_mega"])
        self.assertEqual([x["cp_limit"] for x in state["formats"]],
                         [1500, 2500, None])
        self.assertTrue(all(x["mega_eligible_official_schedule"]
                            for x in state["formats"]))
        self.assertEqual(state["official_source_url"], OFFICIAL_SOURCE)
        self.assertFalse(state["ready_for_live_legal_team_recommendations"])
        self.assertIn("not_live_game_verification", state["status"])

    def test_oct_13_change_is_exact_at_published_utc_boundary(self):
        old = format_window(at("2026-10-13T19:59:59+00:00"))
        new = format_window(at("2026-10-13T20:00:00+00:00"))
        self.assertEqual(old["formats"][0]["format_id"], "great_mega")
        self.assertEqual(new["formats"][0]["format_id"], "great")
        self.assertFalse(new["formats"][0]["mega_eligible_official_schedule"])
        self.assertEqual([x["format_id"] for x in new["formats"]],
                         ["great", "ultra_mega", "little"])
        self.assertEqual(new["formats"][-1]["cp_limit"], 500)
        self.assertTrue(new["formats"][-1]["special_cup_eligibility_not_implemented"])

    def test_october_twentieth_switch_to_ultra_and_fantasy(self):
        out = format_window(at("2026-10-20T16:01:00-04:00"))
        self.assertEqual([x["format_id"] for x in out["formats"]],
                         ["ultra", "master_mega", "fantasy"])
        self.assertFalse(out["formats"][0]["mega_eligible_official_schedule"])
        self.assertFalse(out["formats"][2]["mega_eligible_official_schedule"])

    def test_october_27_halloween_and_november_dst_close(self):
        old = format_window(at("2026-10-27T19:59:59+00:00"))
        new = format_window(at("2026-10-27T20:00:00+00:00"))
        self.assertEqual(old["formats"][-1]["format_id"], "fantasy")
        self.assertEqual([x["format_id"] for x in new["formats"]],
                         ["master", "mega_halloween"])
        self.assertTrue(new["formats"][-1]["mega_eligible_official_schedule"])
        self.assertFalse(new["formats"][-1]["special_cup_eligibility_not_implemented"])
        self.assertEqual(new["window_end_exclusive_utc"], "2026-11-03T21:00:00+00:00")
        self.assertEqual(format_window(at("2026-11-03T20:59:59+00:00"))["formats"][-1]["format_id"],
                         "mega_halloween")
        self.assertEqual(format_window(at("2026-11-03T21:00:00+00:00"))["formats"][0]["format_id"],
                         "great_mega")

    def test_tz_conversion_is_instant_based_and_not_user_locale_guessed(self):
        same = (
            at("2026-10-13T20:00:00+00:00"),
            at("2026-10-13T16:00:00-04:00"),
            at("2026-10-13T13:00:00-07:00"),
        )
        windows = [format_window(x) for x in same]
        self.assertEqual(len({x["window_start_inclusive_utc"] for x in windows}), 1)
        self.assertEqual(len({x["as_of_utc"] for x in windows}), 1)

    def test_november_rotations_change_at_four_eastern(self):
        rotations = (
            ("2026-11-03", ["master", "mega_halloween"], ["great_mega", "ultra_mega", "master_mega"]),
            ("2026-11-10", ["great_mega", "ultra_mega", "master_mega"], ["great", "ultra_mega", "laic_2026"]),
            ("2026-11-17", ["great", "ultra_mega", "laic_2026"], ["ultra", "master_mega", "laic_2026"]),
            ("2026-11-24", ["ultra", "master_mega", "laic_2026"], ["master", "mega_catch"]),
        )
        for day, before, after in rotations:
            with self.subTest(day=day):
                old = format_window(at(day + "T15:59:59-05:00"))
                new = format_window(at(day + "T16:00:00-05:00"))
                self.assertEqual([x["format_id"] for x in old["formats"]], before)
                self.assertEqual([x["format_id"] for x in new["formats"]], after)

    def test_mega_catch_cup_is_reported_during_the_published_overlap(self):
        state = format_window(at("2026-11-25T01:00:00-05:00"))
        master, catch = state["formats"]
        self.assertFalse(master["mega_eligible_official_schedule"])
        self.assertEqual(catch["official_name"], "Mega Catch Cup: Great League Edition")
        self.assertEqual(catch["cp_limit"], 1500)
        self.assertTrue(catch["mega_eligible_official_schedule"])
        self.assertTrue(catch["special_cup_eligibility_not_implemented"])
        self.assertFalse(state["ready_for_live_legal_team_recommendations"])
        self.assertEqual(state["window_end_exclusive_utc"], "2026-12-01T21:00:00+00:00")

    def test_naive_invalid_and_outside_schedule_fail_closed(self):
        invalid = (
            at("2026-10-10T12:00:00"),
            "2026-10-10T12:00:00Z",
            None,
            at("2026-09-08T19:59:59+00:00"),
            at("2026-12-01T21:00:00+00:00"),
            at("2027-01-01T00:00:00+00:00"),
        )
        for instant in invalid:
            with self.subTest(instant=instant), self.assertRaises(ValueError):
                format_window(instant)

    def test_cli_requires_an_explicit_offset_not_current_system_clock(self):
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(["--at", "2026-10-13T16:00:00-04:00"]), 0)
        result = json.loads(output.getvalue())
        self.assertEqual(result["formats"][0]["format_id"], "great")
        with self.assertRaisesRegex(ValueError, "Offset-aware"):
            format_window(datetime(2026, 10, 10))


if __name__ == "__main__":
    unittest.main()

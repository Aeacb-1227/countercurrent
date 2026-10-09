"""Ensure invalid scope values cannot pollute any behavioral evidence stream."""
import unittest
from datetime import date

from countercurrent.evidence_schema import validate_evidence_bounds
from countercurrent.decision_evidence import scope_events
from countercurrent.action_evidence import scope_opportunities
from countercurrent.move_cast_evidence import select_casts
from countercurrent.backline_evidence import backline_evidence

DAY = date(2026, 10, 9)
BAD_WINDOWS = (
    {"max_age_days": True},
    {"max_age_days": 2.5},
    {"max_age_days": -1},
    {"rating_min": True},
    {"rating_max": False},
    {"rating_min": -10},
    {"rating_max": 5001},
    {"rating_min": float("nan")},
    {"rating_max": float("inf")},
    {"rating_min": 2300, "rating_max": 2200},
)


def scoped_shields(**kw):
    return scope_events((), as_of=DAY, format_id="great-mega", league="great",
                        source_kind="firsthand", role="opponent", **kw)


def scoped_actions(**kw):
    return scope_opportunities((), as_of=DAY, format_id="great-mega",
                               league="great", source_kind="firsthand",
                               role="opponent", kind="charge_timing", **kw)


def scoped_casts(**kw):
    return select_casts((), as_of=DAY, format_id="great-mega",
                        league="great", source_kind="firsthand",
                        role="opponent", species="melmetal", **kw)


def scoped_backlines(**kw):
    return backline_evidence((), as_of=DAY, format_id="great-mega",
                             league="great", source_kind="firsthand",
                             lead="melmetal", **kw)


class EvidenceScopeIntegrityTests(unittest.TestCase):
    def test_identical_invalid_windows_rejected_across_evidence_types(self):
        for window in BAD_WINDOWS:
            for f in (scoped_shields, scoped_actions, scoped_casts,
                      scoped_backlines):
                with self.subTest(window=window, stream=f.__name__):
                    with self.assertRaises(ValueError):
                        f(**window)

    def test_legitimate_scopes_still_work(self):
        self.assertEqual(scoped_shields(rating_min=2000,rating_max=2200),())
        self.assertEqual(scoped_actions(rating_min=2000,rating_max=2200),())
        self.assertEqual(scoped_casts(rating_min=2000,rating_max=2200),())
        self.assertEqual(scoped_backlines(rating_min=2000,rating_max=2200)
                         ["status"],"insufficient_evidence")
        validate_evidence_bounds(max_age_days=0, rating_min=0, rating_max=5000)

    def test_backline_support_thresholds_are_not_truthy_booleans(self):
        for scope in (
            {"min_relevant_battles":True},
            {"min_complete_battles":False},
            {"min_complete_fraction":True},
            {"min_complete_fraction":float("nan")},
            {"min_complete_fraction":-0.1},
            {"min_complete_fraction":1.1},
        ):
            with self.subTest(scope=scope):
                with self.assertRaises(ValueError):
                    scoped_backlines(**scope)


if __name__ == "__main__":
    unittest.main()

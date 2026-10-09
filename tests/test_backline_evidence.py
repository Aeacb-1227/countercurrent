import unittest
from datetime import date, timedelta

from countercurrent.backline_evidence import backline_evidence
from countercurrent.observations import Observation


def team(i, *, lead="melmetal", second="cramorant", third="altaria",
         fmt="great-mega", kind="firsthand", rating=2050,
         day=date(2026,10,7), source="recording"):
    return Observation(
        source=source,battle_id=str(i),observed_date=day,format_id=fmt,
        league="great",source_kind=kind,opponent_lead=lead,
        opponent_backline=(second,third),rating=rating,
    )


def analyze(rows, *, lead="melmetal", reveal=(), as_of=date(2026,10,9),
            minimum=30, complete_minimum=15, coverage=.5):
    return backline_evidence(rows,as_of=as_of,format_id="great-mega",
       league="great",source_kind="firsthand",lead=lead,
       revealed_backline=reveal, min_relevant_battles=minimum,
       min_complete_battles=complete_minimum,min_complete_fraction=coverage)


class HiddenBacklineEvidenceTests(unittest.TestCase):
    def test_sparse_data_abstains(self):
        result=analyze([team(0)])
        self.assertEqual(result["status"],"insufficient_evidence")

    def test_positive_observation_counts_and_order_independent(self):
        rows=[team(i) for i in range(40)]
        rows += [team(i+100,second="quagsire",third="skeledirge") for i in range(10)]
        result=analyze(rows)
        self.assertEqual(result["status"],"exploratory_observed_cooccurrences")
        self.assertEqual(result["complete_backlines"],50)
        self.assertEqual(result["candidate_cooccurrences"][0]["unordered_backline"],["altaria","cramorant"])
        self.assertAlmostEqual(result["candidate_cooccurrences"][0]["share_among_complete_observations"],.8)

    def test_unseen_member_not_counted_as_absent(self):
        rows=[team(i) for i in range(20)]
        rows += [team(i+100,second="cramorant",third=None) for i in range(20)]
        result=analyze(rows)
        self.assertEqual(result["status"],"exploratory_observed_cooccurrences")
        self.assertEqual(result["censored_matched_backlines"],20)
        self.assertEqual(result["candidate_cooccurrences"][0]["observed_sample_lower_bound"],.5)
        self.assertEqual(result["candidate_cooccurrences"][0]["permissive_upper_bound"],1.)
        self.assertEqual(result["complete_reveal_coverage"],.5)

    def test_candidate_bounds_exclude_incompatible_censored_members(self):
        rows=[team(i) for i in range(20)]
        rows += [team(i+100,second="quagsire",third="skeledirge")
                 for i in range(5)]
        rows += [team(i+200,second="cramorant",third=None) for i in range(10)]
        rows += [team(i+300,second="quagsire",third=None) for i in range(7)]
        rows += [team(i+400,second=None,third=None) for i in range(3)]
        result=analyze(rows)
        self.assertEqual(result["positive_reveal_matches"],45)
        self.assertEqual(result["censored_matched_backlines"],20)
        cases={tuple(item["unordered_backline"]):item
               for item in result["candidate_cooccurrences"]}
        first=cases[("altaria","cramorant")]
        second=cases[("quagsire","skeledirge")]
        self.assertEqual(first["compatible_censored_battles"],13)
        self.assertEqual(first["incompatible_censored_battles"],7)
        self.assertAlmostEqual(first["observed_sample_lower_bound"],20/45)
        self.assertAlmostEqual(first["permissive_upper_bound"],33/45)
        self.assertEqual(second["compatible_censored_battles"],10)
        self.assertAlmostEqual(second["permissive_upper_bound"],15/45)
        self.assertLess(first["permissive_upper_bound"],40/45)

    def test_censored_duplicate_member_must_match_pair_multiplicity(self):
        # Even unusual duplicate-species observations must not match by
        # set membership alone: two same species need two observed slots.
        rows=[team(i,second="cramorant",third="cramorant")
              for i in range(30)]
        rows += [team(i+100,second="altaria",third=None)
                 for i in range(10)]
        result=analyze(rows)
        case=result["candidate_cooccurrences"][0]
        self.assertEqual(case["compatible_censored_battles"],0)
        self.assertEqual(case["incompatible_censored_battles"],10)
        self.assertAlmostEqual(case["permissive_upper_bound"],30/40)

    def test_low_reveal_coverage_abstains(self):
        rows=[team(i) for i in range(5)]
        rows += [team(i+100,third=None) for i in range(35)]
        result=analyze(rows)
        self.assertEqual(result["status"],"insufficient_evidence")

    def test_revealed_member_query_uses_positive_evidence_only(self):
        rows=[team(i,second="cramorant",third="altaria") for i in range(30)]
        rows += [team(i+100,second=None,third=None) for i in range(5)]
        rows += [team(i+200,second="quagsire",third="skeledirge") for i in range(10)]
        result=analyze(rows,reveal=("cramorant",))
        self.assertEqual(result["positive_reveal_matches"],30)
        self.assertEqual(result["partial_cases_excluded_as_unknown"],5)
        self.assertEqual(result["battles_with_lead"],45)
        self.assertEqual(result["candidate_cooccurrences"][0]["unordered_backline"],["altaria","cramorant"])

    def test_insufficient_unseen_slots_are_not_labeled_unknown(self):
        rows=[team(i,second="cramorant",third="altaria") for i in range(40)]
        rows += [team(i+100,second="quagsire",third=None) for i in range(7)]
        rows += [team(i+200,second=None,third=None) for i in range(5)]
        rows += [team(i+300,second="quagsire",third="skeledirge") for i in range(3)]
        result=analyze(rows,reveal=("cramorant","altaria"))
        self.assertEqual(result["positive_reveal_matches"],40)
        # Two requested missing members cannot fit in one unknown slot.
        self.assertEqual(result["observations_incompatible_with_reveal"],10)
        self.assertEqual(result["partial_cases_excluded_as_unknown"],5)
        self.assertEqual(result["complete_backlines"],40)

    def test_single_missing_reveal_remains_possible_in_one_unknown_slot(self):
        rows=[team(i,second="cramorant",third="altaria") for i in range(40)]
        rows += [team(i+100,second="quagsire",third=None) for i in range(7)]
        result=analyze(rows,reveal=("cramorant",))
        self.assertEqual(result["positive_reveal_matches"],40)
        self.assertEqual(result["partial_cases_excluded_as_unknown"],7)
        self.assertEqual(result["observations_incompatible_with_reveal"],0)

    def test_cross_format_or_age_not_pooled(self):
        rows=[team(i) for i in range(31)]
        rows += [team(i+100,fmt="ultra",second="quagsire",third="skeledirge") for i in range(20)]
        rows += [team(i+200,day=date(2026,8,1),second="quagsire") for i in range(20)]
        result=analyze(rows)
        self.assertEqual(result["battles_with_lead"],31)

    def test_duplicate_conflict_rejected(self):
        with self.assertRaisesRegex(ValueError,"Conflicting"):
            analyze([team(1),team(1,third="quagsire")])

    def test_unknown_rating_not_negative(self):
        rows=[team(i,rating=None) for i in range(50)]
        result=backline_evidence(rows,as_of=date(2026,10,9),
             format_id="great-mega",league="great",source_kind="firsthand",
             lead="melmetal",rating_min=1900,rating_max=2200)
        self.assertEqual(result["battles_with_lead"],0)
        self.assertEqual(result["status"],"insufficient_evidence")

    def test_empty_source_and_future_dated_not_included(self):
        rows=[team(i,day=date(2026,10,10)) for i in range(40)]
        result=analyze(rows)
        self.assertEqual(result["battles_with_lead"],0)

if __name__=="__main__":
    unittest.main()

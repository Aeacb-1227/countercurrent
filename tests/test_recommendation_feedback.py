import unittest
from datetime import date
from dataclasses import replace
from countercurrent.recommendation_feedback import AdviceOutcome,feedback_review


def outcome(i,*,decision="accepted",result="win",consent=False):
    return AdviceOutcome(
        "advice-1","fixture","battle-"+str(i),date(2026,10,9),
        "great-mega",decision,result,"submitted-team-sha",
        "self_report",2050,"",consent)


class RecommendationFeedbackTests(unittest.TestCase):
    def test_no_causal_claim_even_when_rejection_has_perfect_wins(self):
        rows=[outcome(i,decision="rejected",result="win") for i in range(20)]
        rows += [outcome(i+20,decision="accepted",
                         result="loss" if i<18 else "win") for i in range(20)]
        report=feedback_review(rows,advice_id="advice-1",format_id="great-mega")
        self.assertEqual(report["outcomes_by_decision"]["rejected"]["observed_win_share"],1)
        self.assertEqual(report["outcomes_by_decision"]["accepted"]["observed_win_share"],.1)
        self.assertIsNone(report["causal_uplift"])
        self.assertFalse(report["automatic_model_update"])
        self.assertFalse(report["training_authorized_here"])

    def test_missing_comparison_is_unknown_not_zero_win_rate(self):
        report=feedback_review([outcome(1)],advice_id="advice-1",
                               format_id="great-mega")
        self.assertIsNone(report["outcomes_by_decision"]["rejected"]["observed_win_share"])
        self.assertEqual(report["outcomes_by_decision"]["accepted"]["battles"],1)

    def test_duplicate_battle_counted_once_conflicts_rejected(self):
        same=outcome(1)
        report=feedback_review([same,same],advice_id="advice-1",
                               format_id="great-mega")
        self.assertEqual(report["outcomes_by_decision"]["accepted"]["battles"],1)
        with self.assertRaisesRegex(ValueError,"Conflicting"):
            feedback_review([same,replace(same,decision="rejected")],
                            advice_id="advice-1",format_id="great-mega")

    def test_one_battle_two_distinct_advice_ids(self):
        a=outcome(1)
        b=replace(a,advice_id="second-advice",decision="rejected")
        one=feedback_review([a,b,a],advice_id="advice-1",format_id="great-mega")
        two=feedback_review([a,b],advice_id="second-advice",format_id="great-mega")
        self.assertEqual(one["outcomes_by_decision"]["accepted"]["battles"],1)
        self.assertEqual(two["outcomes_by_decision"]["rejected"]["battles"],1)

    def test_underlying_battle_facts_cannot_contradict(self):
        a=outcome(1)
        b=replace(a,advice_id="second-advice",result="loss")
        with self.assertRaisesRegex(ValueError,"underlying battle facts"):
            feedback_review([a,b],advice_id="advice-1",format_id="great-mega")

    def test_consent_does_not_alone_trigger_auto_training(self):
        report=feedback_review([outcome(1,consent=True)],
                               advice_id="advice-1",format_id="great-mega")
        self.assertFalse(report["training_authorized_here"])
        self.assertFalse(report["automatic_model_update"])
        with self.assertRaisesRegex(ValueError,"explicitly boolean"):
            replace(outcome(1),consent_for_model_training="false")


if __name__=="__main__":
    unittest.main()

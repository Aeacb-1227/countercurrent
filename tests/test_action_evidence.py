import json
import unittest
from dataclasses import asdict
from datetime import date, timedelta

from countercurrent.action_evidence import (
    ActionOpportunity, read_opportunities, scope_opportunities,
)
from countercurrent.action_model import ActionBaseline, evaluate_actions


def event(n, *, kind="charge_timing", action="throw",
          proof=None, day=date(2026,10,8), fmt="great-mega", role="opponent",
          source_kind="firsthand", species="melmetal", opponent="cramorant",
          shields=1, source="video", event_id="0", rating=2050,
          revealed=()):
    if proof is None:
        proof={"charge_timing":"charged_attack_ready_by_move_count",
               "switch_timing":"timer_unlocked_and_bench_available"}[kind]
    return ActionOpportunity(
        source, str(n), event_id, day, fmt, "great", source_kind,
        role, kind, species, opponent, action, proof, shields, 1, "video_001#frame_10", rating, revealed,
    )


def serialized(row):
    value=asdict(row)
    value["date"]=value["date"].isoformat()
    return json.dumps(value)


class EventEvidenceTests(unittest.TestCase):
    def test_round_trip(self):
        items=(event(1, revealed=("altaria",)), event(2))
        self.assertEqual(read_opportunities(serialized(r) for r in items),items)

    def test_missing_video_trace_is_rejected(self):
        from dataclasses import replace
        with self.assertRaisesRegex(ValueError,"reviewable evidence"):
            replace(event(1),evidence_ref="")

    def test_do_not_infer_hold_when_no_charge_ready(self):
        with self.assertRaisesRegex(ValueError,"Missing verified"):
            event(1,action="hold",proof="unknown_energy")

    def test_do_not_infer_stay_when_switch_locked(self):
        with self.assertRaisesRegex(ValueError,"Missing verified"):
            event(1,kind="switch_timing",action="stay",proof="switch_clock_locked")

    def test_switch_not_a_valid_charge_action(self):
        with self.assertRaisesRegex(ValueError,"Action is not valid"):
            event(1,kind="charge_timing",action="switch")

    def test_rejects_conflicting_duplicate_event(self):
        items=(event(1),event(1,action="hold"))
        with self.assertRaisesRegex(ValueError,"Conflicting"):
            read_opportunities(serialized(r) for r in items)

    def test_one_battle_multiple_opportunities(self):
        items=(event(1),event(1,event_id="second",action="hold"))
        self.assertEqual(len(read_opportunities(serialized(r) for r in items)),2)

    def test_no_hidden_label_in_input(self):
        value=json.loads(serialized(event(1)))
        value["opponent_unrevealed_team"]="quagsire"
        with self.assertRaisesRegex(ValueError,"Unexpected fields"):
            read_opportunities([json.dumps(value)])

    def test_scope_by_format_source_actor_rating(self):
        items=(event(1),event(2,fmt="ultra"),event(3,source_kind="tournament"),
               event(4,role="self"),event(5,rating=None),
               event(6,kind="switch_timing",action="stay"))
        chosen=scope_opportunities(items,as_of=date(2026,10,9),format_id="great-mega",
                    league="great",source_kind="firsthand",role="opponent",
                    kind="charge_timing",rating_min=2000,rating_max=2200)
        self.assertEqual(len(chosen),1)
        self.assertEqual(chosen[0].battle_id,"1")

    def test_cannot_invent_opportunity_from_low_energy(self):
        with self.assertRaises(ValueError):
            event(1,kind="charge_timing",action="hold",
                  proof="charged_attack_was_not_reachable")


class BehaviorModelTests(unittest.TestCase):
    def test_too_few_battles_abstains(self):
        out=ActionBaseline([event(i) for i in range(7)]).predict(event("new"))
        self.assertEqual(out["status"],"insufficient_evidence")
        self.assertIsNone(out["probabilities"])

    def test_matched_choice_model(self):
        rows=[event(i, action="throw" if i%4 else "hold") for i in range(50)]
        p=ActionBaseline(rows).predict(event("new"))
        self.assertEqual(p["level"],"exact_public_context")
        self.assertAlmostEqual(sum(p["probabilities"].values()),1.0)
        self.assertGreater(p["probabilities"]["throw"],.65)

    def test_switch_actions(self):
        rows=[event(i,kind="switch_timing",action="switch" if i%3 else "stay")
              for i in range(50)]
        p=ActionBaseline(rows).predict(event("new",kind="switch_timing",action="stay"))
        self.assertEqual(p["status"],"exploratory")
        self.assertIn("switch",p["probabilities"])
        self.assertGreater(p["probabilities"]["switch"],.55)

    def test_out_of_scope_abstains(self):
        rows=[event(i) for i in range(60)]
        out=ActionBaseline(rows).predict(event("new",role="self"))
        self.assertIsNone(out["probabilities"])

    def test_mixed_decisions_rejected(self):
        with self.assertRaisesRegex(ValueError,"Cannot pool"):
            ActionBaseline([event(1),event(2,kind="switch_timing",action="stay")])

    def test_exact_duplicate_does_not_inflate_support(self):
        rows=[event(i) for i in range(19)]
        many=rows+[rows[0]]*100
        pred=ActionBaseline(many,detailed_min=20,coarse_min=20,overall_min=20).predict(event("new"))
        self.assertIsNone(pred["probabilities"])

    def test_conflicting_duplicate_training_fails_closed(self):
        with self.assertRaisesRegex(ValueError,"Conflicting duplicate"):
            ActionBaseline([event(1,action="throw"),event(1,action="hold")])

    def test_distinct_battles_not_events_control_support(self):
        rows=[event(0,event_id=str(i),action="hold") for i in range(35)]
        rows += [event(i,action="throw") for i in range(1,8)]
        prediction=ActionBaseline(rows).predict(event("new"))
        self.assertEqual(prediction["status"],"insufficient_evidence")

    def test_battlewise_scoring_and_forward_holdout(self):
        rows=[]
        for i in range(80):
            rows.append(event(i, day=date(2026,9,1)+timedelta(days=i),
                              action="throw" if i%4 else "hold"))
        result=evaluate_actions(rows)
        self.assertEqual(result["status"],"evaluated_on_held_out_sample")
        self.assertEqual(result["test_battles"],20)
        self.assertIn("model_brier",result)
        self.assertGreaterEqual(result["model_log_loss"],0)

    def test_all_same_day_actions_abstain_from_forward_validation(self):
        rows=[event(i) for i in range(80)]
        result=evaluate_actions(rows)
        self.assertEqual(result["status"],"insufficient_evidence")
        self.assertEqual(result["reason"],"no_strictly_later_holdout_date")

    def test_small_holdout_abstains(self):
        rows=[event(i) for i in range(10)]
        result=evaluate_actions(rows)
        self.assertEqual(result["status"],"insufficient_evidence")

    def test_support_gates_reject_bool_float_and_nonpositive_values(self):
        rows=[event(i) for i in range(8)]
        for bad in (0, 1, -3, 2.5, True, "20", None):
            for parameter in ("detailed_min", "coarse_min", "overall_min"):
                with self.subTest(parameter=parameter, value=bad):
                    with self.assertRaisesRegex(ValueError, "support thresholds"):
                        ActionBaseline(rows, **{parameter: bad})
        # Legal custom thresholds still allow abstention rather than forced estimates.
        pred=ActionBaseline(rows, detailed_min=9, coarse_min=9,
                            overall_min=9).predict(event("new"))
        self.assertEqual(pred["status"], "insufficient_evidence")

    def test_holdout_gates_reject_unrepresentative_one_battle_override(self):
        rows=[event(i) for i in range(8)]
        for bad in (0, 1, -1, 2.5, True, "10", None):
            for parameter in ("min_train", "min_test"):
                with self.subTest(parameter=parameter, value=bad):
                    with self.assertRaisesRegex(ValueError, "evaluation thresholds"):
                        evaluate_actions(rows, **{parameter: bad})


if __name__=="__main__":
    unittest.main()

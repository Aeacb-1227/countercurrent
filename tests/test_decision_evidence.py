import json
import unittest
from dataclasses import asdict
from datetime import date, timedelta

from countercurrent.decision_evidence import (
    ShieldEvent, load_events, scope_events, chronological_split,
    InsufficientTemporalSeparation,
)
from countercurrent.shield_model import EmpiricalShieldModel, evaluate_temporally


def shield_event(n, *, day=date(2026,10,8), source="user_video", fmt="gl-mega",
                 role="opponent", source_kind="firsthand", shields=1, action="shield",
                 defender="cramorant", attacker="altaria", rating=2050,
                 event_id="1", previous=()):
    return ShieldEvent(
        source, str(n), event_id, day, fmt, "great", source_kind, role,
        defender, attacker, shields, action, rating, previous,
    )


def event_json(e):
    d=asdict(e)
    d["date"]=e.date.isoformat()
    return json.dumps(d)


class DecisionEvidenceTests(unittest.TestCase):
    def test_jsonl_round_trip(self):
        rows=(shield_event("a",previous=("FLY",)),shield_event("b"))
        self.assertEqual(load_events(event_json(x) for x in rows),rows)

    def test_reject_forced_shield_choice(self):
        with self.assertRaises(ValueError):
            shield_event("a",shields=0,action="no_shield")

    def test_same_battle_can_have_two_distinct_shield_prompts(self):
        rows=[shield_event("a",event_id="1"),shield_event("a",event_id="2",action="no_shield")]
        self.assertEqual(len(load_events(event_json(x) for x in rows)),2)

    def test_reject_conflicting_event(self):
        rows=[shield_event("a"),shield_event("a",action="no_shield")]
        with self.assertRaisesRegex(ValueError,"Conflicting"):
            load_events(event_json(x) for x in rows)

    def test_unknown_untrusted_fields_fail(self):
        d=json.loads(event_json(shield_event("a")))
        d["opponent_hidden_charged_move"]="SHADOW_BALL"
        with self.assertRaisesRegex(ValueError,"Unexpected"):
            load_events((json.dumps(d),))

    def test_rating_and_format_and_role_filter(self):
        rows=[shield_event("a"),shield_event("b",fmt="ultra"),
              shield_event("c",role="self"),shield_event("d",rating=None),
              shield_event("e",source_kind="crowdsourced")]
        selected=scope_events(rows,format_id="gl-mega",league="great",
             source_kind="firsthand",role="opponent",as_of=date(2026,10,9),
             rating_min=2000,rating_max=2200)
        self.assertEqual([x.battle_id for x in selected],["a"])

    def test_holdout_does_not_split_one_battle(self):
        rows=[shield_event("a",day=date(2026,10,1),event_id="one"),
              shield_event("a",day=date(2026,10,1),event_id="two"),
              shield_event("b",day=date(2026,10,2)),
              shield_event("c",day=date(2026,10,3))]
        train,test=chronological_split(rows,holdout=.34)
        self.assertTrue(set(x.battle_key for x in train).isdisjoint(x.battle_key for x in test))

    def test_date_boundary_keeps_each_calendar_day_together(self):
        rows=[shield_event(i,day=date(2026,10,1)) for i in range(15)]
        rows += [shield_event(i+15,day=date(2026,10,2)) for i in range(15)]
        rows += [shield_event(i+30,day=date(2026,10,3)) for i in range(10)]
        train,test=chronological_split(reversed(rows),holdout=.25)
        self.assertEqual((len(train),len(test)),(30,10))
        self.assertLess(max(x.date for x in train),min(x.date for x in test))
        self.assertTrue({x.battle_key for x in train}.isdisjoint(
            {x.battle_key for x in test}))

    def test_same_day_cannot_be_called_forward_holdout(self):
        with self.assertRaises(InsufficientTemporalSeparation):
            chronological_split([shield_event(i) for i in range(40)])

    def test_inconsistent_dates_inside_one_battle_rejected(self):
        rows=[shield_event("a",day=date(2026,10,1),event_id="first"),
              shield_event("a",day=date(2026,10,2),event_id="second"),
              shield_event("b",day=date(2026,10,3))]
        with self.assertRaisesRegex(ValueError,"Inconsistent dates"):
            chronological_split(rows)

    def test_requires_two_battles(self):
        with self.assertRaises(ValueError):
            chronological_split([shield_event("a")])


class ShieldModelTests(unittest.TestCase):
    def test_rare_sample_abstains(self):
        model=EmpiricalShieldModel([shield_event(i) for i in range(3)])
        prediction=model.predict(shield_event("new"))
        self.assertEqual(prediction["status"],"insufficient_evidence")
        self.assertIsNone(prediction["probability"])

    def test_pair_predicts_with_supported_specific_context(self):
        rows=[shield_event(i,action="shield" if i%4 else "no_shield") for i in range(40)]
        pred=EmpiricalShieldModel(rows).predict(shield_event("new"))
        self.assertEqual(pred["level"],"matched_pair_and_reveals")
        self.assertTrue(.6 < pred["probability"] < .8)

    def test_mismatched_pair_backs_off_not_makes_up_probability(self):
        rows=[shield_event(i,action="no_shield") for i in range(35)]
        pred=EmpiricalShieldModel(rows).predict(shield_event("new",attacker="melmetal"))
        self.assertEqual(pred["level"],"same_shield_count")
        self.assertLess(pred["probability"],.2)

    def test_repeated_decisions_one_battle_weight_cap(self):
        rows=[shield_event(i,action="shield") for i in range(35)]
        rows.extend(shield_event(0, event_id=str(j),action="no_shield") for j in range(2,20))
        pred=EmpiricalShieldModel(rows).predict(shield_event("new"))
        self.assertGreater(pred["probability"],.7)
        self.assertLessEqual(pred["support"],35)

    def test_identical_repeated_event_does_not_change_model(self):
        rows=[shield_event(i,action="shield" if i%4 else "no_shield")
              for i in range(35)]
        rows.append(shield_event(0,event_id="second",action="shield"))
        target=shield_event("new")
        baseline=EmpiricalShieldModel(rows).predict(target)
        repeated=EmpiricalShieldModel(rows+[rows[0]]*100).predict(target)
        self.assertEqual(repeated["probability"],baseline["probability"])
        self.assertEqual(repeated["support"],baseline["support"])
        self.assertEqual(repeated["distinct_battles"],baseline["distinct_battles"])

    def test_conflicting_duplicate_decisions_fail_closed_in_direct_apis(self):
        a=shield_event("a",action="shield")
        b=shield_event("a",action="no_shield")
        with self.assertRaisesRegex(ValueError,"Conflicting duplicate shield"):
            EmpiricalShieldModel([a,b])
        with self.assertRaisesRegex(ValueError,"Conflicting duplicate shield"):
            evaluate_temporally([a,b,shield_event("other")])

    def test_support_thresholds_cannot_disable_abstention(self):
        for threshold in (0,1,-1,2.0,True):
            with self.subTest(threshold=threshold):
                with self.assertRaisesRegex(ValueError,"support thresholds"):
                    EmpiricalShieldModel([shield_event("a")],
                                         min_global_battles=threshold)

    def test_heldout_thresholds_cannot_disable_abstention(self):
        rows=[shield_event(i) for i in range(8)]
        for bad in (0, 1, -2, 2.5, True, "12", None):
            for parameter in ("min_train_battles", "min_test_battles"):
                with self.subTest(parameter=parameter, value=bad):
                    with self.assertRaisesRegex(ValueError, "evaluation thresholds"):
                        evaluate_temporally(rows, **{parameter:bad})

    def test_heldout_metrics_ignore_identical_duplicate_rows(self):
        rows=[shield_event(i,day=date(2026,10,1) if i<45
                           else date(2026,10,8),
                           action="shield" if i%3 else "no_shield")
              for i in range(60)]
        baseline=evaluate_temporally(rows)
        repeated=evaluate_temporally(rows+[rows[45]]*100)
        self.assertEqual(baseline["status"],"evaluated_on_held_out_sample")
        self.assertEqual(repeated["test_decisions"],baseline["test_decisions"])
        for metric in ("model_brier","baseline_brier",
                       "model_log_loss","baseline_log_loss"):
            self.assertAlmostEqual(repeated[metric],baseline[metric],places=12)

    def test_cannot_train_across_unrelated_formats(self):
        rows=[shield_event("1",fmt="gl-mega"),shield_event("2",fmt="master")]
        with self.assertRaisesRegex(ValueError,"Cannot pool"):
            EmpiricalShieldModel(rows)

    def test_cross_format_prediction_abstains(self):
        rows=[shield_event(i,fmt="gl-mega") for i in range(35)]
        result=EmpiricalShieldModel(rows).predict(shield_event("new",fmt="ultra"))
        self.assertEqual(result["status"],"insufficient_evidence")
        self.assertIsNone(result["probability"])

    def test_mixed_source_kind_holdout_is_rejected(self):
        rows=[shield_event(i) for i in range(40)]
        rows[5]=shield_event(5,source_kind="crowdsourced")
        with self.assertRaisesRegex(ValueError,"Cannot pool"):
            evaluate_temporally(rows)

    def test_same_day_shields_abstain_from_temporal_validation(self):
        rows=[shield_event(i) for i in range(80)]
        result=evaluate_temporally(rows)
        self.assertEqual(result["status"],"insufficient_evidence")
        self.assertEqual(result["reason"],"no_strictly_later_holdout_date")

    def test_small_holdout_has_no_claim_of_calibration(self):
        rows=[shield_event(i,day=date(2026,10,1)) for i in range(12)]
        rows.extend(shield_event(i+100,day=date(2026,10,8)) for i in range(3))
        score=evaluate_temporally(rows)
        self.assertEqual(score["status"],"insufficient_evidence")

    def test_holdout_metrics_weight_each_battle_not_each_shield_prompt(self):
        from dataclasses import replace
        rows=[]
        for i in range(60):
            day=date(2026,10,1) if i < 45 else date(2026,10,8)
            rows.append(shield_event(i,day=day,
                      action="shield" if i % 3 else "no_shield"))
        reference=evaluate_temporally(rows)
        self.assertEqual(reference["status"],"evaluated_on_held_out_sample")
        repeated=list(rows)
        # One held-out battle has many observed prompts, but is still one
        # independent match, not twenty independent samples.
        repeated.extend(replace(rows[45], event_id=f"again-{j}")
                        for j in range(1,20))
        amended=evaluate_temporally(repeated)
        self.assertEqual(amended["test_battles"],reference["test_battles"])
        self.assertGreater(amended["test_decisions"],reference["test_decisions"])
        for metric in ("model_brier","baseline_brier",
                       "model_log_loss","baseline_log_loss"):
            self.assertAlmostEqual(amended[metric],reference[metric],places=12)

    def test_out_of_sample_scores_against_baseline(self):
        rows=[]
        for i in range(40):
            day=date(2026,10,1) + timedelta(days=i//8)
            rows.append(shield_event(i,day=day,action="shield" if i%5 else "no_shield"))
        out=evaluate_temporally(rows,min_train_battles=20,min_test_battles=7)
        self.assertEqual(out["status"],"evaluated_on_held_out_sample")
        # Calendar-date grouping keeps the final eight matches together.
        self.assertEqual(out["test_decisions"],8)
        self.assertGreaterEqual(out["model_brier"],0)
        self.assertGreaterEqual(out["baseline_brier"],0)

if __name__=="__main__":
    unittest.main()

import json
import unittest
from math import log
from dataclasses import asdict
from datetime import date, timedelta

from countercurrent.catalog import Catalog
from countercurrent.move_cast_evidence import (
    CastContext,CastRecord,read_casts,select_casts,validate_casts_against_catalog,
)
from countercurrent.move_cast_model import CastMixBaseline,evaluate_casts


def cast(i, *, move="FLY", name="cramorant", opponent="melmetal",
         prior=(), kind="firsthand", role="opponent",
         day=date(2026,10,8), source="video", id="1", rating=2050):
    ctx=CastContext("great-mega","great",kind,role,name,opponent,1,1,prior)
    return CastRecord(source,str(i),id,day,ctx,move,f"video_{i}.mp4#00:39",rating)


def raw(row):
    value=asdict(row)
    value["date"]=row.date.isoformat()
    return json.dumps(value)


class CastEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog=Catalog.pinned()

    def test_cast_round_trip(self):
        x=(cast(1),cast(2,prior=("DIVE",)))
        self.assertEqual(read_casts(map(raw,x)),x)

    def test_no_label_leak_into_context(self):
        x=json.loads(raw(cast(1)))
        x["context"]["cast_move"]="FLY"
        with self.assertRaisesRegex(ValueError,"Unexpected cast context"):
            read_casts((json.dumps(x),))

    def test_unknown_fields_rejected(self):
        x=json.loads(raw(cast(1)))
        x["opponent_future_switch"]="altaria"
        with self.assertRaisesRegex(ValueError,"Unexpected cast"):
            read_casts((json.dumps(x),))

    def test_conflicting_cast_label_for_same_event_fails(self):
        with self.assertRaisesRegex(ValueError,"Conflicting"):
            read_casts(map(raw,(cast(1),cast(1,move="DIVE"))))

    def test_known_legal_casts_validate(self):
        self.assertTrue(validate_casts_against_catalog((cast(1,move="DIVE"),cast(2,move="FLY")),self.catalog))

    def test_unknown_move_or_species_fails(self):
        with self.assertRaisesRegex(ValueError,"not a selectable"):
            validate_casts_against_catalog((cast(1,move="MEGA_RAY"),),self.catalog)
        with self.assertRaisesRegex(ValueError,"Unknown species"):
            validate_casts_against_catalog((cast(2,name="fake_mon"),),self.catalog)

    def test_third_source_legal_move_cannot_be_equipped_with_two_existing(self):
        # Every move is in Sableye's source pool, but not all can be equipped.
        sample=cast("one",name="sableye",move="FOUL_PLAY",
                    prior=("POWER_GEM","SHADOW_SNEAK"))
        with self.assertRaisesRegex(ValueError,"one cast history"):
            validate_casts_against_catalog((sample,),self.catalog)
        with self.assertRaisesRegex(ValueError,"one cast history"):
            CastMixBaseline((sample,),self.catalog)

    def test_publicly_revealed_pair_limits_both_cast_forecasts(self):
        early = [cast(i, name="sableye", move="POWER_GEM" if i < 12 else "FOUL_PLAY") for i in range(48)]
        later = [cast(i, name="sableye", move="POWER_GEM", prior=("POWER_GEM", "SHADOW_SNEAK"),
                      day=date(2026,10,9)) for i in range(48,64)]
        probabilities = CastMixBaseline(early, self.catalog).predict(later[0].context)["probabilities"]
        self.assertEqual(set(probabilities), {"POWER_GEM", "SHADOW_SNEAK"})
        self.assertAlmostEqual(sum(probabilities.values()), 1)
        pseudocount = 4 / len(self.catalog.species["sableye"]["chargedMoves"])
        expected_loss = -log((12 + pseudocount) / (12 + 2*pseudocount))
        report = evaluate_casts((*early, *later), self.catalog)
        self.assertAlmostEqual(report["model_log_loss"], expected_loss)
        self.assertAlmostEqual(report["baseline_log_loss"], expected_loss)

    def test_disjoint_annotations_cannot_hide_three_moves_in_one_battle(self):
        from dataclasses import replace
        rows=[
            cast("same",name="sableye",move="FOUL_PLAY",id="1"),
            cast("same",name="sableye",move="POWER_GEM",id="2"),
            cast("same",name="sableye",move="SHADOW_SNEAK",id="3"),
        ]
        with self.assertRaisesRegex(ValueError,"one battle"):
            validate_casts_against_catalog(rows,self.catalog)
        # The same labels in three independent battles are not an impossible
        # equipped set; the model must distinguish specimens by battle.
        independent=tuple(replace(r,battle_id=str(i)) for i,r in enumerate(rows))
        self.assertTrue(validate_casts_against_catalog(independent,self.catalog))

    def test_two_move_history_and_repeated_casts_are_allowed(self):
        rows=(
            cast("battle",name="sableye",move="FOUL_PLAY",id="1"),
            cast("battle",name="sableye",move="POWER_GEM",
                 prior=("FOUL_PLAY",),id="2"),
            cast("battle",name="sableye",move="FOUL_PLAY",
                 prior=("FOUL_PLAY","POWER_GEM"),id="3"),
        )
        self.assertTrue(validate_casts_against_catalog(rows,self.catalog))

    def test_dynamic_extra_is_not_ordinary_charged_pool(self):
        with self.assertRaisesRegex(ValueError,"not a selectable"):
            validate_casts_against_catalog(
                (cast(1,name="beedrill_mega",move="FELL_STINGER_PLUS"),),self.catalog)

    def test_rating_filters_and_scope(self):
        rows=(cast(1),cast(2,kind="tournament"),cast(3,rating=None),
              cast(4,role="self"),cast(5,name="altaria"))
        selected=select_casts(rows,as_of=date(2026,10,9),format_id="great-mega",
                 league="great",source_kind="firsthand",role="opponent",
                 species="cramorant",rating_min=1900,rating_max=2100)
        self.assertEqual(len(selected),1)


class CastModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog=Catalog.pinned()

    def test_small_sample_abstains(self):
        model=CastMixBaseline([cast(i) for i in range(5)],self.catalog)
        self.assertIsNone(model.predict(cast(100).context)["probabilities"])

    def test_never_claim_equipped_two_moves(self):
        rows=[cast(i,move="FLY" if i%4 else "DIVE") for i in range(50)]
        prediction=CastMixBaseline(rows,self.catalog).predict(cast("new").context)
        self.assertEqual(prediction["status"],"exploratory_cast_frequencies")
        self.assertEqual(set(prediction["probabilities"]),set(self.catalog.species["cramorant"]["chargedMoves"]))
        self.assertAlmostEqual(sum(prediction["probabilities"].values()),1)
        self.assertIn("NOT equipped",prediction["warning"])

    def test_cast_model_is_not_outcome_leakage(self):
        rows=[cast(i,move="FLY" if i%2 else "DIVE") for i in range(50)]
        model=CastMixBaseline(rows,self.catalog)
        one=model.predict(cast(100,move="FLY").context)
        two=model.predict(cast(100,move="DIVE").context)
        self.assertEqual(one,two)

    def test_mixed_league_abstains_at_fit(self):
        rows=[cast(1),CastRecord("v","2","1",date(2026,10,9),
                                CastContext("ultra","ultra","firsthand","opponent",
                                            "cramorant","melmetal",1,1),"FLY","v.mp4")]
        with self.assertRaisesRegex(ValueError,"Mixed"):
            CastMixBaseline(rows,self.catalog)

    def test_temporal_scores_only_after_minimum_support(self):
        rows=[cast(i,day=date(2026,9,1)+timedelta(days=i),
                   move="FLY" if i%3 else "DIVE") for i in range(80)]
        result=evaluate_casts(rows,self.catalog)
        self.assertEqual(result["status"],"evaluated_on_held_out_sample")
        self.assertEqual(result["test_battles"],20)
        self.assertGreaterEqual(result["model_log_loss"],0)

    def test_all_same_day_casts_abstain_from_forward_validation(self):
        rows=[cast(i) for i in range(80)]
        result=evaluate_casts(rows,self.catalog)
        self.assertEqual(result["status"],"insufficient_evidence")
        self.assertEqual(result["reason"],"no_strictly_later_holdout_date")

    def test_small_holdout_abstains(self):
        rows=[cast(i) for i in range(8)]
        result=evaluate_casts(rows,self.catalog)
        self.assertEqual(result["status"],"insufficient_evidence")

    def test_support_thresholds_must_be_integer_and_at_least_two(self):
        rows=[cast(i) for i in range(8)]
        for bad in (0, 1, -2, 2.5, True, "35", None):
            for parameter in ("min_context_battles", "min_species_battles"):
                with self.subTest(parameter=parameter, value=bad):
                    with self.assertRaisesRegex(ValueError, "support thresholds"):
                        CastMixBaseline(rows, self.catalog, **{parameter: bad})
        pred=CastMixBaseline(rows, self.catalog,
                             min_context_battles=9, min_species_battles=9
                             ).predict(cast("new").context)
        self.assertEqual(pred["status"], "insufficient_evidence")

    def test_holdout_thresholds_cannot_disable_evidence_gate(self):
        rows=[cast(i) for i in range(8)]
        for bad in (0, 1, -2, 2.5, True, "12", None):
            for parameter in ("min_train", "min_test"):
                with self.subTest(parameter=parameter, value=bad):
                    with self.assertRaisesRegex(ValueError, "evaluation thresholds"):
                        evaluate_casts(rows, self.catalog, **{parameter: bad})

    def test_conflicting_cast_training_labels_are_rejected(self):
        with self.assertRaisesRegex(ValueError,"Conflicting"):
            CastMixBaseline((cast(1),cast(1,move="DIVE")),self.catalog)


if __name__=="__main__":
    unittest.main()

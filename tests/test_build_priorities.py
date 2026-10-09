import json
import unittest

from countercurrent.build_priorities import RankedCandidate, parse_ranked_jsonl, prioritize_build_gaps
from countercurrent.catalog import Catalog
from countercurrent.roster import Roster, RosterFlag, Specimen


def candidate(rank, species, fast, charged, *, fmt="great-mega", evidence="hypothesis"):
    return RankedCandidate(species,fast,charged,fmt,rank,"heldout://fixture",
                           evidence,False,1500)


class PriorityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog=Catalog.pinned()

    def test_unowned_higher_rank_remains_higher(self):
        ranked=[
            candidate(1,"cramorant","PECK",("DIVE","FLY")),
            candidate(2,"melmetal","THUNDER_SHOCK",("DOUBLE_IRON_BASH","DYNAMIC_PUNCH")),
        ]
        flags=(RosterFlag("cramorant","not_owned_confirmed"),
               RosterFlag("melmetal","owned_confirmed"))
        mel=Specimen("dib","melmetal","THUNDER_SHOCK",
                    ("DOUBLE_IRON_BASH","DYNAMIC_PUNCH"),"user_confirmed",
                    build_ready=True,cp=1482)
        report=prioritize_build_gaps(ranked,Roster(flags,(mel,)),self.catalog,
                                     format_id="great-mega")
        self.assertEqual([x["species_id"] for x in report["objective_rankings"]],
                         ["cramorant","melmetal"])
        self.assertEqual(report["build_priorities"][0]["species_id"],"cramorant")
        self.assertEqual(report["objective_rankings"][1]["build_status"],"ready_move_confirmed")
        self.assertEqual(report["build_priorities"][0]["objective_rank"],1)

    def test_unknown_ownership_not_a_negative(self):
        ranked=[candidate(1,"altaria","DRAGON_BREATH",("MOONBLAST","FLAMETHROWER"))]
        out=prioritize_build_gaps(ranked,Roster(),self.catalog,format_id="great-mega")
        self.assertEqual(out["build_priorities"][0]["build_status"],"ownership_unknown")
        self.assertIn("do not assume",out["build_priorities"][0]["next_step"])
        self.assertEqual(out["build_priorities"][0]["elite_source_flags"],["MOONBLAST"])

    def test_owned_missing_moves_does_not_assume_tms(self):
        ranked=[candidate(1,"melmetal","THUNDER_SHOCK",("DOUBLE_IRON_BASH","DYNAMIC_PUNCH"))]
        mel=Specimen("one","melmetal","THUNDER_SHOCK",
                     ("ROCK_SLIDE","DYNAMIC_PUNCH"),"user_confirmed",
                     build_ready=True,cp=1472)
        out=prioritize_build_gaps(ranked,Roster(specimens=(mel,)),self.catalog,format_id="great-mega")
        row=out["build_priorities"][0]
        self.assertEqual(row["build_status"],"owned_needs_move_change")
        self.assertIn("TM feasibility",row["next_step"])
        self.assertEqual(row["elite_source_flags"],["DOUBLE_IRON_BASH"])

    def test_unresolved_form_cannot_be_upgraded_to_owned(self):
        ranked=[candidate(1,"corsola_galarian","ASTONISH",("POWER_GEM","ROCK_BLAST"))]
        roster=Roster(flags=(RosterFlag("UNRESOLVED::corsola","owned_form_unresolved"),))
        out=prioritize_build_gaps(ranked,roster,self.catalog,format_id="great-mega")
        self.assertEqual(out["build_priorities"][0]["build_status"],"owned_form_unresolved")

    def test_no_ranked_candidates_is_honest(self):
        result=prioritize_build_gaps([],Roster(),self.catalog,format_id="great-mega")
        self.assertEqual(result["status"],"insufficient_objective_evidence")

    def test_invalid_moveset_rejected(self):
        ranked=[candidate(1,"melmetal","PECK",("DYNAMIC_PUNCH",))]
        with self.assertRaisesRegex(ValueError,"moveset mismatch"):
            prioritize_build_gaps(ranked,Roster(),self.catalog,format_id="great-mega")

    def test_cross_format_ranks_not_pooled(self):
        ranked=[candidate(1,"melmetal","THUNDER_SHOCK",("DYNAMIC_PUNCH",),fmt="ultra")]
        with self.assertRaisesRegex(ValueError,"different formats"):
            prioritize_build_gaps(ranked,Roster(),self.catalog,format_id="great-mega")

    def test_ranked_data_parser_requires_provenance_and_unique_rank(self):
        first={"species_id":"melmetal","fast_move":"THUNDER_SHOCK",
               "charged_moves":["DOUBLE_IRON_BASH","DYNAMIC_PUNCH"],
               "format_id":"great-mega","objective_rank":1,
               "score_reference":"analysis-run-001"}
        result=parse_ranked_jsonl([json.dumps(first)])
        self.assertEqual(result[0].objective_rank,1)
        second={**first,"species_id":"cramorant",
                "fast_move":"PECK","charged_moves":["FLY"],
                "objective_rank":1}
        with self.assertRaisesRegex(ValueError,"rank repeated"):
            parse_ranked_jsonl([json.dumps(first),json.dumps(second)])

    def test_ranked_not_confused_with_validated(self):
        ranked=[candidate(1,"cramorant","PECK",("FLY","DIVE"))]
        out=prioritize_build_gaps(ranked,Roster(),self.catalog,format_id="great-mega")
        self.assertEqual(out["objective_rankings"][0]["objective_quality"],"hypothesis")
        self.assertFalse(out["objective_rankings"][0]["rules_verified"])


if __name__=="__main__":
    unittest.main()

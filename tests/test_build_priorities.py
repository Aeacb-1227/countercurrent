"""No strategic ranking is available until the optimizer is validated."""
import json
import unittest

from countercurrent.build_priorities import MovesetInquiry, parse_unranked_jsonl, assess_readiness
from countercurrent.catalog import Catalog
from countercurrent.roster import Roster, RosterFlag, Specimen


def inquiry(species, fast, charged, fmt="great-mega"):
    return MovesetInquiry(species,fast,charged,fmt)


class BuildReadinessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog=Catalog.pinned()

    def test_readiness_does_not_imply_rank_or_build_priority(self):
        candidates=[
            inquiry("melmetal","THUNDER_SHOCK",("DOUBLE_IRON_BASH","DYNAMIC_PUNCH")),
            inquiry("cramorant","PECK",("DIVE","FLY")),
        ]
        flags=(RosterFlag("cramorant","not_owned_confirmed"),
               RosterFlag("melmetal","owned_confirmed"))
        mel=Specimen("dib","melmetal","THUNDER_SHOCK",
                     ("DOUBLE_IRON_BASH","DYNAMIC_PUNCH"),"user_confirmed",
                     build_ready=True,cp=1482)
        out=assess_readiness(candidates,Roster(flags,(mel,)),self.catalog,
                             format_id="great-mega")
        self.assertFalse(out["ranking_available"])
        self.assertEqual(out["strategic_rankings"],[])
        self.assertEqual(out["build_priorities"],[])
        self.assertEqual([x["species_id"] for x in out["readiness_checks"]],
                         ["cramorant","melmetal"])  # alphabetical, NOT strength
        self.assertEqual(out["readiness_checks"][0]["readiness_state"],
                         "not_owned_confirmed")
        self.assertEqual(out["readiness_checks"][1]["readiness_state"],
                         "equipped_and_build_marked_ready")
        for row in out["readiness_checks"]:
            self.assertNotIn("objective_rank",row)
            self.assertNotIn("score",row)

    def test_unknown_not_negative(self):
        c=[inquiry("altaria","DRAGON_BREATH",("MOONBLAST","FLAMETHROWER"))]
        out=assess_readiness(c,Roster(),self.catalog,format_id="great-mega")
        row=out["readiness_checks"][0]
        self.assertEqual(row["ownership_state"],"ownership_unknown")
        self.assertEqual(row["readiness_state"],"ownership_unknown")
        self.assertIn("Check collection",row["next_verification_step"])
        self.assertEqual(row["elite_source_flags"],["MOONBLAST"])

    def test_owned_nonmatching_elite_move_unverified_tm_access(self):
        c=[inquiry("melmetal","THUNDER_SHOCK",("DOUBLE_IRON_BASH","DYNAMIC_PUNCH"))]
        mel=Specimen("one","melmetal","THUNDER_SHOCK",
                     ("ROCK_SLIDE","DYNAMIC_PUNCH"),"user_confirmed",
                     build_ready=True,cp=1472)
        out=assess_readiness(c,Roster(specimens=(mel,)),self.catalog,format_id="great-mega")
        row=out["readiness_checks"][0]
        self.assertEqual(row["readiness_state"],"owned_moveset_differs")
        self.assertIn("Elite/legacy",row["next_verification_step"])
        self.assertIn("DOUBLE_IRON_BASH",row["elite_source_flags"])

    def test_invalid_specimen_never_establishes_ready_state(self):
        entry=inquiry("melmetal","THUNDER_SHOCK",("DOUBLE_IRON_BASH","DYNAMIC_PUNCH"))
        bad=Specimen("bad","melmetal","PECK",
                     ("DOUBLE_IRON_BASH","DYNAMIC_PUNCH"),
                     "user_confirmed",build_ready=True)
        out=assess_readiness([entry],Roster(specimens=(bad,)),
                             self.catalog,format_id="great-mega")
        self.assertEqual(out["readiness_checks"][0]["readiness_state"],
                         "specimen_source_conflict")
        self.assertFalse(out["ranking_available"])

    def test_unresolved_form_not_assumed_owned(self):
        c=[inquiry("corsola_galarian","ASTONISH",("POWER_GEM","ROCK_BLAST"))]
        roster=Roster(flags=(RosterFlag("UNRESOLVED::corsola","owned_form_unresolved"),))
        out=assess_readiness(c,roster,self.catalog,format_id="great-mega")
        self.assertEqual(out["readiness_checks"][0]["readiness_state"],
                         "owned_form_unresolved")

    def test_empty_list_has_no_priority(self):
        out=assess_readiness([],Roster(),self.catalog,format_id="great-mega")
        self.assertEqual(out["strategic_rankings"],[])
        self.assertEqual(out["build_priorities"],[])
        self.assertFalse(out["ranking_available"])

    def test_invalid_moveset_rejected(self):
        c=[inquiry("melmetal","PECK",("DYNAMIC_PUNCH",))]
        with self.assertRaisesRegex(ValueError,"moveset mismatch"):
            assess_readiness(c,Roster(),self.catalog,format_id="great-mega")

    def test_mixed_formats_rejected(self):
        c=[inquiry("melmetal","THUNDER_SHOCK",("DYNAMIC_PUNCH",),fmt="ultra")]
        with self.assertRaisesRegex(ValueError,"different formats"):
            assess_readiness(c,Roster(),self.catalog,format_id="great-mega")

    def test_parser_strictly_rejects_any_rank_or_score(self):
        row={"species_id":"melmetal","fast_move":"THUNDER_SHOCK",
             "charged_moves":["DOUBLE_IRON_BASH","DYNAMIC_PUNCH"],
             "format_id":"great-mega"}
        self.assertEqual(len(parse_unranked_jsonl([json.dumps(row)])),1)
        for name,value in [("objective_rank",1),("strategic_rank",1),
                           ("score",.99),("priority",1)]:
            with self.subTest(field=name),self.assertRaisesRegex(ValueError,"unranked"):
                parse_unranked_jsonl([json.dumps({**row,name:value})])

    def test_deduplicated_input_and_alphabetical_output(self):
        a={"species_id":"melmetal","fast_move":"THUNDER_SHOCK",
           "charged_moves":["DYNAMIC_PUNCH"],"format_id":"great-mega"}
        b={"species_id":"altaria","fast_move":"DRAGON_BREATH",
           "charged_moves":["MOONBLAST"],"format_id":"great-mega"}
        items=parse_unranked_jsonl(map(json.dumps,[a,b,a]))
        self.assertEqual([i.species_id for i in items],["altaria","melmetal"])


if __name__=="__main__":
    unittest.main()

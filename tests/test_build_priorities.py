import json
import unittest

from countercurrent.build_priorities import (
    CandidateToCheck, parse_unranked_jsonl, inspect_build_readiness,
)
from countercurrent.catalog import Catalog
from countercurrent.roster import Roster, RosterFlag, Specimen


def candidate(species, fast, charged, *, fmt="great-mega",
              evidence="unverified"):
    return CandidateToCheck(
        species,fast,charged,fmt,"",evidence,False,1500,
    )


class UnrankedBuildReadinessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog=Catalog.pinned()

    def test_no_strategic_rank_or_priority_when_optimizer_is_incomplete(self):
        unranked=[
            candidate("melmetal","THUNDER_SHOCK",("DOUBLE_IRON_BASH","DYNAMIC_PUNCH")),
            candidate("cramorant","PECK",("DIVE","FLY")),
        ]
        roster=Roster(flags=(
            RosterFlag("cramorant","not_owned_confirmed"),
            RosterFlag("melmetal","owned_confirmed"),
        ),specimens=(
            Specimen("dib","melmetal","THUNDER_SHOCK",
                     ("DOUBLE_IRON_BASH","DYNAMIC_PUNCH"),"user_confirmed",
                     build_ready=True,cp=1482),
        ))
        report=inspect_build_readiness(unranked,roster,self.catalog,format_id="great-mega")
        self.assertEqual(report["status"],"unranked_readiness_only")
        self.assertEqual(report["strategy_ranking_status"],"disabled_pending_validated_optimizer")
        self.assertEqual([x["species_id"] for x in report["candidate_checks"]],
                         ["cramorant","melmetal"])  # Alphabetical, NOT list ordering
        self.assertEqual([x["species_id"] for x in report["requires_attention"]],
                         ["cramorant"])
        self.assertEqual([x["species_id"] for x in report["confirmed_ready"]],
                         ["melmetal"])
        self.assertEqual(report["display_order"],"alphabetical_not_strategic")
        for row in report["candidate_checks"]:
            self.assertFalse({"objective_rank","strategic_rank",
                              "objective_score","strategic_score","priority"} & row.keys())
        self.assertNotIn("objective_rankings",report)
        self.assertNotIn("build_priorities",report)

    def test_unknown_ownership_is_not_absence_or_a_build_priority(self):
        rows=[candidate("altaria","DRAGON_BREATH",
                        ("MOONBLAST","FLAMETHROWER"))]
        out=inspect_build_readiness(rows,Roster(),self.catalog,
                                    format_id="great-mega")
        self.assertEqual(out["requires_attention"][0]["build_status"],"ownership_unknown")
        self.assertIn("do not assume",out["requires_attention"][0]["inspection_action"])
        self.assertEqual(out["requires_attention"][0]["elite_source_flags"],["MOONBLAST"])

    def test_owned_missing_move_does_not_assume_elite_tm_available(self):
        candidates=[candidate("melmetal","THUNDER_SHOCK",
                              ("DOUBLE_IRON_BASH","DYNAMIC_PUNCH"))]
        mel=Specimen("one","melmetal","THUNDER_SHOCK",
                     ("ROCK_SLIDE","DYNAMIC_PUNCH"),"user_confirmed",
                     build_ready=True,cp=1472)
        out=inspect_build_readiness(candidates,Roster(specimens=(mel,)),
                                    self.catalog,format_id="great-mega")
        row=out["requires_attention"][0]
        self.assertEqual(row["build_status"],"owned_needs_move_change")
        self.assertIn("TM feasibility",row["inspection_action"])
        self.assertEqual(row["elite_source_flags"],["DOUBLE_IRON_BASH"])

    def test_unresolved_form_remains_unresolved(self):
        rows=[candidate("corsola_galarian","ASTONISH",
                        ("POWER_GEM","ROCK_BLAST"))]
        roster=Roster(flags=(RosterFlag("UNRESOLVED::corsola",
                                        "owned_form_unresolved"),))
        out=inspect_build_readiness(rows,roster,self.catalog,format_id="great-mega")
        self.assertEqual(out["requires_attention"][0]["build_status"],
                         "owned_form_unresolved")

    def test_no_candidates_returns_no_unearned_priority(self):
        out=inspect_build_readiness([],Roster(),self.catalog,format_id="great-mega")
        self.assertEqual(out["status"],"no_candidates_to_check")
        self.assertEqual(out["candidate_checks"],[])
        self.assertEqual(out["strategy_ranking_status"],"disabled_pending_validated_optimizer")

    def test_invalid_source_moveset_rejected(self):
        rows=[candidate("melmetal","PECK",("DYNAMIC_PUNCH",))]
        with self.assertRaisesRegex(ValueError,"moveset mismatch"):
            inspect_build_readiness(rows,Roster(),self.catalog,format_id="great-mega")

    def test_formats_not_mixed(self):
        rows=[candidate("melmetal","THUNDER_SHOCK",
                        ("DYNAMIC_PUNCH",),fmt="ultra")]
        with self.assertRaisesRegex(ValueError,"different formats"):
            inspect_build_readiness(rows,Roster(),self.catalog,format_id="great-mega")

    def test_parser_accepts_unranked_candidates_and_sorts_alphabetically(self):
        a={"species_id":"melmetal","fast_move":"THUNDER_SHOCK",
           "charged_moves":["DOUBLE_IRON_BASH","DYNAMIC_PUNCH"],
           "format_id":"great-mega"}
        b={"species_id":"cramorant","fast_move":"PECK",
           "charged_moves":["FLY"],"format_id":"great-mega"}
        parsed=parse_unranked_jsonl([json.dumps(a),json.dumps(b)])
        self.assertEqual([x.species_id for x in parsed],["cramorant","melmetal"])
        self.assertTrue(all(not hasattr(x,"objective_rank") for x in parsed))

    def test_legacy_ranked_files_refused_instead_of_disguised_as_readiness(self):
        base={"species_id":"melmetal","fast_move":"THUNDER_SHOCK",
              "charged_moves":["DOUBLE_IRON_BASH","DYNAMIC_PUNCH"],
              "format_id":"great-mega"}
        for field in ("objective_rank","strategic_rank","rank",
                      "objective_score","strategic_score","score_reference"):
            with self.subTest(field=field),self.assertRaisesRegex(ValueError,
                         "Strategic ranks/scores are disabled"):
                parse_unranked_jsonl([json.dumps({**base,field:1})])

    def test_duplicate_candidate_identity_rejected(self):
        a={"species_id":"melmetal","fast_move":"THUNDER_SHOCK",
           "charged_moves":["DOUBLE_IRON_BASH","DYNAMIC_PUNCH"],
           "format_id":"great-mega"}
        with self.assertRaisesRegex(ValueError,"Duplicate unranked candidate"):
            parse_unranked_jsonl([json.dumps(a),json.dumps(a)])

    def test_hypothetical_evidence_does_not_become_objective_rank(self):
        rows=[candidate("cramorant","PECK",("FLY","DIVE"),
                        evidence="simulated_unvalidated")]
        out=inspect_build_readiness(rows,Roster(),self.catalog,format_id="great-mega")
        result=out["candidate_checks"][0]
        self.assertEqual(result["evidence_quality"],"simulated_unvalidated")
        self.assertFalse(result["rules_verified"])
        self.assertNotIn("objective_rank",result)


if __name__=="__main__":
    unittest.main()

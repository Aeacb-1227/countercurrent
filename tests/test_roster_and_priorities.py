import json
import unittest
from dataclasses import asdict
from pathlib import Path
import tempfile

from countercurrent.roster import (
    Specimen, parse_roster_json, import_legacy_flags, verify_move_access,
    save_roster_local,
)
from countercurrent.catalog import Catalog
from countercurrent.build_priorities import Candidate, build_priorities


class RosterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog=Catalog.pinned()

    def test_historic_flags_preserve_form_uncertainty_and_no_move_assumptions(self):
        lines=("canonical_species_id,display_name,ownership_state\n"
               "melmetal,Melmetal,owned_confirmed\n"
               "UNRESOLVED::zapdos,Zapdos,owned_form_unresolved\n")
        specimens=import_legacy_flags(lines)
        self.assertEqual(specimens[0].ownership,"owned_confirmed")
        self.assertEqual(specimens[0].charged_moves,())
        self.assertEqual(specimens[0].verified_moves,())
        self.assertEqual(specimens[1].ownership,"owned_form_unresolved")

    def test_specific_elite_move_verification_requires_specimen_equipped(self):
        user=Specimen("melmetal-1","melmetal",ownership="owned_confirmed",
                 build_state="built_confirmed",fast_move="THUNDER_SHOCK",
                 charged_moves=("DOUBLE_IRON_BASH","DYNAMIC_PUNCH"),
                 verified_moves=("THUNDER_SHOCK","DOUBLE_IRON_BASH"),
                 evidence_type="user_confirmed")
        result=verify_move_access(user,self.catalog)
        self.assertIn("DOUBLE_IRON_BASH",result["elite_equipped_verified"])
        self.assertIn("DYNAMIC_PUNCH",result["unverified_equipped_moves"])

    def test_elite_learnset_is_not_account_possession_proof(self):
        user=Specimen("melmetal-2","melmetal",ownership="owned_confirmed")
        result=verify_move_access(user,self.catalog)
        self.assertEqual(result["elite_equipped_verified"],[])
        self.assertIn("DOUBLE_IRON_BASH",result["source_elite_options"])

    def test_screenshot_reference_is_required_and_does_not_mean_automatic_review(self):
        with self.assertRaisesRegex(ValueError,"evidence reference"):
            Specimen("one","melmetal",ownership="owned_confirmed",
                     evidence_type="in_game_screenshot")
        user=Specimen("one","melmetal",ownership="owned_confirmed",
                fast_move="THUNDER_SHOCK",
                verified_moves=("THUNDER_SHOCK",),
                evidence_type="in_game_screenshot",
                source_ref="private/recording-42#frame-10")
        result=verify_move_access(user,self.catalog)
        self.assertEqual(result["evidence_type"],"in_game_screenshot")
        self.assertIn("not_independently_reviewed",result["confirmation_strength"])

    def test_form_unresolved_can_never_be_exact_owned(self):
        with self.assertRaisesRegex(ValueError,"Unresolved form"):
            Specimen("one","UNRESOLVED::zapdos",ownership="owned_confirmed")

    def test_conflicting_specimen_id_rejected(self):
        a=Specimen("one","cramorant",ownership="owned_confirmed")
        b=Specimen("one","melmetal",ownership="owned_confirmed")
        with self.assertRaisesRegex(ValueError,"Conflicting"):
            parse_roster_json(json.dumps([asdict(a),asdict(b)]))

    def test_no_invented_ivs(self):
        s=Specimen("one","cramorant",ownership="owned_confirmed")
        self.assertIsNone(s.ivs)

    def test_known_ivs_round_trip(self):
        s=Specimen("one","cramorant",ownership="owned_confirmed",ivs=(1,15,14))
        self.assertEqual(parse_roster_json(json.dumps([asdict(s)])),(s,))

    def test_reject_more_than_two_charged_moves(self):
        with self.assertRaisesRegex(ValueError,"At most two"):
            Specimen("one","cramorant",charged_moves=("FLY","DIVE","BRAVE_BIRD"))

    def test_reject_verified_unlisted_moves(self):
        with self.assertRaisesRegex(ValueError,"on this specimen"):
            Specimen("one","cramorant",verified_moves=("FLY",))

    def test_save_roster_does_not_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"roster.json"
            save_roster_local((Specimen("one","cramorant"),),path)
            self.assertTrue(path.exists())
            with self.assertRaisesRegex(ValueError,"Refusing"):
                save_roster_local((Specimen("two","melmetal"),),path)


class WishlistTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog=Catalog.pinned()

    def candidate(self,species,fast,charged,score):
        return Candidate(species,fast,charged,score,"independent-proxy-run-2026-10-09")

    def test_unbiased_order_even_if_best_candidate_not_owned(self):
        chosen=(
            self.candidate("cramorant","PECK",("FLY","DIVE"),.99),
            self.candidate("melmetal","THUNDER_SHOCK",("DOUBLE_IRON_BASH","DYNAMIC_PUNCH"),.73),
        )
        owned=(Specimen("one","melmetal",ownership="owned_confirmed"),)
        result=build_priorities(chosen,owned,self.catalog)
        self.assertEqual([x["species_id"] for x in result["candidates"]],
                         ["cramorant","melmetal"])
        self.assertEqual(result["candidates"][0]["competitive_score_unchanged"],.99)
        self.assertEqual(result["candidates"][0]["status"],"ownership_unknown")
        self.assertEqual(result["candidates"][1]["status"],"owned_needs_verification_or_build")

    def test_missing_is_only_missing_when_explicitly_confirmed(self):
        c=(self.candidate("cramorant","PECK",("FLY","DIVE"),.88),)
        unknown=build_priorities(c,(),self.catalog)
        self.assertEqual(unknown["candidates"][0]["status"],"ownership_unknown")
        missing=build_priorities(c,(Specimen("one","cramorant",
                    ownership="confirmed_unowned"),),self.catalog)
        self.assertEqual(missing["candidates"][0]["status"],"acquisition_confirmed_missing")

    def test_ready_requires_explicit_built_and_exact_equipped_moves(self):
        c=(self.candidate("melmetal","THUNDER_SHOCK",
                          ("DOUBLE_IRON_BASH","DYNAMIC_PUNCH"),.80),)
        s=Specimen("one","melmetal",ownership="owned_confirmed",
                   build_state="built_confirmed",fast_move="THUNDER_SHOCK",
                   charged_moves=("DOUBLE_IRON_BASH","DYNAMIC_PUNCH"),
                   verified_moves=("THUNDER_SHOCK","DOUBLE_IRON_BASH","DYNAMIC_PUNCH"))
        result=build_priorities(c,(s,),self.catalog)["candidates"][0]
        self.assertEqual(result["status"],"ready_verified")
        self.assertEqual(result["ready_specimens"],["one"])

    def test_unresolved_regional_form_prompts_verification_not_absence(self):
        c=(self.candidate("zapdos_galarian","COUNTER",
                          ("BRAVE_BIRD","CLOSE_COMBAT"),.85),)
        # Use source-declared moves when testing form distinctions.
        p=self.catalog.species["zapdos_galarian"]
        c=(self.candidate("zapdos_galarian",p["fastMoves"][0],
                          tuple(p["chargedMoves"][:2]),.85),)
        flags=(Specimen("legacy-1","UNRESOLVED::zapdos",
                        ownership="owned_form_unresolved"),)
        result=build_priorities(c,flags,self.catalog)
        self.assertEqual(result["candidates"][0]["status"],"verify_exact_form")

    def test_score_must_be_independent_and_finite(self):
        with self.assertRaises(ValueError):
            self.candidate("cramorant","PECK",("FLY","DIVE"),float("nan"))

    def test_unverified_legacy_does_not_claim_elite_owned(self):
        c=(self.candidate("melmetal","THUNDER_SHOCK",
                          ("DOUBLE_IRON_BASH","DYNAMIC_PUNCH"),.9),)
        r=build_priorities(c,(Specimen("one","melmetal",
              ownership="owned_confirmed"),),self.catalog)["candidates"][0]
        self.assertIn("DOUBLE_IRON_BASH",r["source_elite_moves"])
        self.assertEqual(r["status"],"owned_needs_verification_or_build")


if __name__=="__main__":
    unittest.main()

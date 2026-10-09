import json
import tempfile
import unittest
from pathlib import Path

from countercurrent.personal_cli import run
from countercurrent.local_vault import PROJECT


class PersonalCLITests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.roster=self.root/"private"/"roster.json"
        self.legacy=self.root/"flags.csv"
        self.legacy.write_text(
            "canonical_species_id,display_name,ownership_state\n"
            "cramorant,Cramorant,owned_confirmed\n"
            "melmetal,Melmetal,owned_confirmed\n"
            "UNRESOLVED::zapdos,Zapdos,owned_form_unresolved\n"
        )

    def test_import_legacy_once_and_inspect(self):
        x=run(["roster-import","--csv",str(self.legacy),"--roster",str(self.roster)])
        self.assertEqual(x["specimens"],3)
        listing=run(["roster-list","--roster",str(self.roster)])
        self.assertEqual(listing["status_counts"]["owned_confirmed"],2)
        self.assertEqual(listing["status_counts"]["owned_form_unresolved"],1)
        with self.assertRaisesRegex(ValueError,"overwrite"):
            run(["roster-import","--csv",str(self.legacy),"--roster",str(self.roster)])

    def test_update_and_audit_an_elite_move(self):
        run(["roster-set","--roster",str(self.roster),"--specimen-id","melmetal-owned-1",
             "--species","melmetal","--ownership","owned_confirmed",
             "--build","built_confirmed","--fast","THUNDER_SHOCK",
             "--charged","DOUBLE_IRON_BASH","--charged","DYNAMIC_PUNCH",
             "--confirmed-equipped","THUNDER_SHOCK",
             "--confirmed-equipped","DOUBLE_IRON_BASH",
             "--confirmed-equipped","DYNAMIC_PUNCH","--ivs","1/4/15",
             "--evidence","user_confirmed"])
        result=run(["roster-audit","--roster",str(self.roster),
                    "--specimen-id","melmetal-owned-1"])
        self.assertEqual(result["results"][0]["move_audit"]["elite_equipped_verified"],
                         ["DOUBLE_IRON_BASH"])
        self.assertEqual(len(result["results"]),1)
        run(["roster-delete","--roster",str(self.roster),
             "--specimen-id","melmetal-owned-1","--confirm"])
        self.assertEqual(run(["roster-list","--roster",str(self.roster)])["specimens"],0)

    def test_no_insufficient_move_verification_is_converted_to_possession(self):
        run(["roster-import","--csv",str(self.legacy),"--roster",str(self.roster)])
        audit=run(["roster-audit","--roster",str(self.roster)])
        mel=[row for row in audit["results"] if row["species"]=="melmetal"][0]
        self.assertEqual(mel["move_audit"]["elite_equipped_verified"],[])
        self.assertIn("DOUBLE_IRON_BASH",mel["move_audit"]["source_elite_options"])

    def test_score_order_independent_of_owner_roster(self):
        choices=self.root/"candidates.json"
        choices.write_text(json.dumps([
            {"species_id":"cramorant","fast_move":"PECK",
             "charged_moves":["FLY","DIVE"],"competitive_score":.95,
             "evidence_ref":"external-unbiased-candidate-run"},
            {"species_id":"melmetal","fast_move":"THUNDER_SHOCK",
             "charged_moves":["DOUBLE_IRON_BASH","DYNAMIC_PUNCH"],
             "competitive_score":.73,"evidence_ref":"external-unbiased-candidate-run"},
        ]))
        run(["roster-import","--csv",str(self.legacy),"--roster",str(self.roster)])
        x=run(["wishlist","--roster",str(self.roster),
               "--candidates",str(choices)])
        self.assertEqual([row["species_id"] for row in x["candidates"]],
                         ["cramorant","melmetal"])
        self.assertEqual(x["candidates"][0]["competitive_score_unchanged"],.95)
        self.assertEqual(x["candidates"][0]["status"],"owned_needs_verification_or_build")

    def test_private_roster_cannot_be_committed_in_checkout(self):
        with self.assertRaisesRegex(ValueError,"inside Git"):
            run(["roster-import","--csv",str(self.legacy),
                 "--roster",str(PROJECT/"roster-private.json")])

    def test_consent_and_deletion_vault_cli(self):
        sample=self.root/"sample.mp4"
        sample.write_bytes(b"synthetic-no-real-footage")
        with self.assertRaises(SystemExit):
            run(["vault-add","--root",str(self.root/"vault"),
                 "--file",str(sample),"--kind","recording",
                 "--origin","private_human","--rights","user_provided_with_rights"])
        result=run(["vault-add","--root",str(self.root/"vault"),
                 "--file",str(sample),"--kind","recording",
                 "--origin","private_human","--rights","user_provided_with_rights",
                 "--consent"])
        assets=run(["vault-list","--root",str(self.root/"vault")])["assets"]
        self.assertEqual(len(assets),1)
        self.assertEqual(result["id"],assets[0]["id"])
        deleted=run(["vault-delete","--root",str(self.root/"vault"),
                     "--id",result["id"],"--confirm"])
        self.assertEqual(deleted["count"],1)
        self.assertFalse(run(["vault-list","--root",str(self.root/"vault")])["assets"])


if __name__=="__main__":
    unittest.main()

import json
import tempfile
import unittest
from pathlib import Path

from countercurrent.private_cli import execute


class LocalCLITests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)

    def test_private_roster_csv_to_unranked_readiness_workflow(self):
        csv=self.root/"flags.csv"
        csv.write_text("canonical_species_id,ownership_state,source_group,notes\n"
                       "melmetal,owned_confirmed,owner,\n"
                       "UNRESOLVED::corsola,owned_form_unresolved,owner,\n")
        dest=self.root/"private-roster.json"
        converted=execute(["roster-import","--input",str(csv),"--output",str(dest)])
        self.assertEqual(converted["species_flags"],2)
        self.assertTrue(dest.is_file())
        self.assertEqual(len(json.loads(dest.read_text())["specimens"]),0)
        moves=self.root/"specimens.jsonl"
        moves.write_text(json.dumps({
            "specimen_id":"dib","species_id":"melmetal",
            "fast_move":"THUNDER_SHOCK",
            "charged_moves":["DOUBLE_IRON_BASH","DYNAMIC_PUNCH"],
            "move_evidence":"user_confirmed","build_ready":True,"cp":1485,
        })+"\n")
        upgraded=self.root/"with-specimens.json"
        execute(["roster-add-specimens","--roster",str(dest),
                 "--input",str(moves),"--output",str(upgraded)])
        audit=execute(["roster-audit","--roster",str(upgraded)])
        self.assertEqual(audit["specimens"],1)
        self.assertEqual(audit["move_checks"][0]["elite_flags"],["DOUBLE_IRON_BASH"])
        candidates=self.root/"unranked-candidates.jsonl"
        entries=[
            {"species_id":"cramorant","fast_move":"PECK",
             "charged_moves":["FLY","DIVE"],"format_id":"great-mega",
             "evidence_quality":"unverified"},
            {"species_id":"melmetal","fast_move":"THUNDER_SHOCK",
             "charged_moves":["DOUBLE_IRON_BASH","DYNAMIC_PUNCH"],
             "format_id":"great-mega","evidence_quality":"unverified"},
        ]
        candidates.write_text("\n".join(json.dumps(x) for x in entries)+"\n")
        report=execute(["build-gaps","--roster",str(upgraded),
                "--candidates",str(candidates),"--format-id","great-mega"])
        self.assertEqual(report["status"],"unranked_readiness_only")
        self.assertEqual(report["requires_attention"][0]["species_id"],"cramorant")
        self.assertEqual(report["requires_attention"][0]["build_status"],"ownership_unknown")
        self.assertEqual(report["confirmed_ready"][0]["build_status"],"ready_move_confirmed")
        self.assertTrue(all("objective_rank" not in x for x in report["candidate_checks"]))

    def test_cli_rejects_old_ranked_candidate_files(self):
        csv=self.root/"empty.csv"
        csv.write_text("canonical_species_id,ownership_state\n")
        roster=self.root/"roster.private.json"
        execute(["roster-import","--input",str(csv),"--output",str(roster)])
        old=self.root/"old-ranked.jsonl"
        old.write_text(json.dumps({
            "species_id":"cramorant","fast_move":"PECK",
            "charged_moves":["FLY","DIVE"],"format_id":"great-mega",
            "objective_rank":1,
        })+"\n")
        with self.assertRaisesRegex(ValueError,"Strategic ranks/scores are disabled"):
            execute(["build-gaps","--roster",str(roster),
                     "--candidates",str(old),"--format-id","great-mega"])

    def test_easy_ownership_and_elite_move_registration(self):
        prior=self.root/"prior.csv"
        prior.write_text("canonical_species_id,ownership_state\n"
                         "cramorant,owned_confirmed\n")
        initial=self.root/"roster.private.json"
        execute(["roster-import","--input",str(prior),"--output",str(initial)])
        owned=self.root/"with-flags.private.json"
        execute(["roster-set-ownership","--roster",str(initial),
                 "--species","melmetal","--state","owned_confirmed",
                 "--output",str(owned)])
        result=self.root/"full.private.json"
        out=execute(["roster-add-specimen","--roster",str(owned),
                    "--species","melmetal","--id","melmetal-with-dib",
                    "--fast","THUNDER_SHOCK",
                    "--charged","DOUBLE_IRON_BASH","--charged","DYNAMIC_PUNCH",
                    "--evidence","user_confirmed","--built","yes",
                    "--cp","1475","--output",str(result)])
        self.assertEqual(out["move_audit"]["status"],"equipped_moves_confirmed")
        self.assertEqual(out["move_audit"]["elite_flags"],["DOUBLE_IRON_BASH"])
        self.assertTrue(result.exists())

    def test_ownership_unknown_not_auto_unowned(self):
        prior=self.root/"empty.csv"
        prior.write_text("canonical_species_id,ownership_state\n")
        initial=self.root/"roster.private.json"
        execute(["roster-import","--input",str(prior),"--output",str(initial)])
        path=self.root/"explicit.private.json"
        out=execute(["roster-set-ownership","--roster",str(initial),
                     "--species","altaria","--state","ownership_unknown",
                     "--output",str(path)])
        self.assertEqual(out["ownership_state"],"ownership_unknown")

    def test_cannot_accidentally_overwrite_roster(self):
        csv=self.root/"positive.csv"
        csv.write_text("canonical_species_id,ownership_state\nmelmetal,owned_confirmed\n")
        target=self.root/"roster.json"
        execute(["roster-import","--input",str(csv),"--output",str(target)])
        with self.assertRaisesRegex(ValueError,"already exists"):
            execute(["roster-import","--input",str(csv),"--output",str(target)])

    def test_vault_consent_and_purge_through_cli(self):
        video=self.root/"recording.mp4"
        video.write_bytes(b"test only")
        vault=str(self.root/"owner-vault")
        created=execute(["vault-add","--vault",vault,"--input",str(video),
                         "--kind","personal_video","--provenance","human_gbl"])
        item_id=created["id"]
        record=execute(["vault-list","--vault",vault])["records"][0]
        self.assertEqual(record["id"],item_id)
        self.assertFalse(record["effective"]["can_train"])
        result=execute(["vault-set","--vault",vault,"--id",item_id,
                        "--status","reviewed","--training","allow"])
        self.assertTrue(result["effective"]["can_train"])
        self.assertFalse(result["effective"]["can_export"])
        result=execute(["vault-set","--vault",vault,"--id",item_id,
                        "--training","deny"])
        self.assertFalse(result["effective"]["can_train"])
        purged=execute(["vault-purge","--vault",vault,"--id",item_id,"--yes"])
        self.assertEqual(purged["purged"],[item_id])
        self.assertTrue(video.exists())

    def test_external_url_only_not_downloading(self):
        vault=str(self.root/"refs")
        result=execute(["vault-add-reference","--vault",vault,
                        "--url","https://example.com/pvp-battle",
                        "--provenance","human_gbl"])
        records=execute(["vault-list","--vault",vault])["records"]
        self.assertEqual(records[0]["source_url"],"https://example.com/pvp-battle")
        self.assertFalse(records[0]["effective"]["can_train"])
        self.assertEqual(list((Path(vault)/"files").iterdir()),[])


if __name__=="__main__":
    unittest.main()

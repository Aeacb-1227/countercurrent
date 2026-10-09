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

    def test_blank_start_does_not_import_historical_ownership(self):
        target=self.root/"fresh.private.json"
        result=execute(["roster-init","--output",str(target)])
        self.assertEqual((result["species_flags"],result["specimens"]),(0,0))
        self.assertEqual(json.loads(target.read_text()),{"flags":[],"specimens":[]})
        self.assertEqual(target.stat().st_mode & 0o777,0o600)
        candidate=self.root/"candidates.jsonl"
        candidate.write_text(json.dumps({
            "species_id":"melmetal","fast_move":"THUNDER_SHOCK",
            "charged_moves":["DOUBLE_IRON_BASH"],"format_id":"great-mega"})+"\n")
        report=execute(["inspect-movesets","--roster",str(target),
                        "--candidates",str(candidate),"--format-id","great-mega"])
        self.assertEqual(report["readiness_checks"][0]["readiness_state"],
                         "ownership_unknown")

    def test_private_roster_import_and_unranked_movesets(self):
        csv=self.root/"flags.csv"
        csv.write_text("canonical_species_id,ownership_state,source_group,notes\n"
                       "melmetal,owned_confirmed,owner,\n"
                       "UNRESOLVED::corsola,owned_form_unresolved,owner,\n")
        dest=self.root/"private-roster.json"
        converted=execute(["roster-import","--input",str(csv),"--output",str(dest)])
        self.assertEqual(converted["species_flags"],2)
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
        self.assertEqual(audit["move_checks"][0]["elite_flags"],["DOUBLE_IRON_BASH"])
        unranked=self.root/"unranked.jsonl"
        entries=[
            {"species_id":"melmetal","fast_move":"THUNDER_SHOCK",
             "charged_moves":["DOUBLE_IRON_BASH","DYNAMIC_PUNCH"],
             "format_id":"great-mega"},
            {"species_id":"cramorant","fast_move":"PECK",
             "charged_moves":["FLY","DIVE"],"format_id":"great-mega"}
        ]
        unranked.write_text("\n".join(json.dumps(x) for x in entries)+"\n")
        report=execute(["inspect-movesets","--roster",str(upgraded),
                        "--candidates",str(unranked),"--format-id","great-mega"])
        self.assertFalse(report["ranking_available"])
        self.assertEqual(report["strategic_rankings"],[])
        self.assertEqual(report["build_priorities"],[])
        self.assertEqual([row["species_id"] for row in report["readiness_checks"]],
                         ["cramorant","melmetal"])
        self.assertEqual(report["readiness_checks"][0]["readiness_state"],
                         "ownership_unknown")
        self.assertEqual(report["readiness_checks"][1]["readiness_state"],
                         "equipped_and_build_marked_ready")

    def test_rejects_ranked_input(self):
        csv=self.root/"flags.csv"
        csv.write_text("canonical_species_id,ownership_state\n")
        dest=self.root/"roster.json"
        execute(["roster-import","--input",str(csv),"--output",str(dest)])
        source=self.root/"ranked.jsonl"
        source.write_text(json.dumps({
            "species_id":"melmetal","fast_move":"THUNDER_SHOCK",
            "charged_moves":["DYNAMIC_PUNCH"],"format_id":"great-mega",
            "objective_rank":1,"score":0.99
        })+"\n")
        with self.assertRaisesRegex(ValueError,"unranked"):
            execute(["inspect-movesets","--roster",str(dest),
                     "--candidates",str(source),"--format-id","great-mega"])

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

    def test_read_only_vault_integrity_audit_through_cli(self):
        video=self.root/"original.mp4"
        video.write_bytes(b"original bytes")
        vault=str(self.root/"integrity-vault")
        added=execute(["vault-add","--vault",vault,"--input",str(video),
                       "--kind","personal_video"])
        before=(Path(vault)/"registry.json").read_bytes()
        report=execute(["vault-audit","--vault",vault])
        self.assertEqual(report["failed"],0)
        self.assertEqual(report["records"][0]["id"],added["id"])
        self.assertEqual(report["records"][0]["integrity"],"verified")
        self.assertEqual((Path(vault)/"registry.json").read_bytes(),before)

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

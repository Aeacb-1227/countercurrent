import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from countercurrent.evidence_vault import EvidenceVault, REPO_ROOT


DAY=date(2026,10,9)


class EvidenceVaultTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.work=Path(self.tmp.name)
        self.vault=EvidenceVault(self.work/"private-evidence")
        self.clip=self.work/"battle.mp4"
        self.clip.write_bytes(b"private test-video bytes, not a playable recording")

    def test_default_private_and_not_used_for_training(self):
        evidence_id=self.vault.add_file(self.clip,kind="personal_video",today=DAY)
        record=next(r for r in self.vault.list_records(today=DAY) if r["id"]==evidence_id)
        self.assertEqual(record["provenance"],"unknown")
        self.assertFalse(record["effective"]["can_analyze"])
        self.assertFalse(record["effective"]["can_train"])
        self.assertFalse(record["effective"]["can_export"])
        self.assertFalse(record["allow_training"])
        self.assertTrue((self.vault.directory/record["file_key"]).is_file())
        self.assertTrue(self.clip.exists())

    def test_review_enables_analysis_but_not_training_or_export(self):
        entry=self.vault.add_file(self.clip,kind="personal_video",today=DAY)
        effective=self.vault.modify(entry,status="reviewed",today=DAY)
        self.assertTrue(effective["can_analyze"])
        self.assertFalse(effective["can_train"])
        self.assertFalse(effective["can_export"])

    def test_user_explicit_training_consent(self):
        entry=self.vault.add_file(self.clip,kind="personal_video",today=DAY)
        effective=self.vault.modify(entry,status="reviewed",allow_training=True,today=DAY)
        self.assertTrue(effective["can_train"])
        self.assertFalse(effective["can_export"])
        effective=self.vault.modify(entry,allow_training=False,today=DAY)
        self.assertFalse(effective["can_train"])

    def test_usage_gate_blocks_unapproved_training_and_export(self):
        entry=self.vault.add_file(self.clip,kind="personal_video",today=DAY)
        with self.assertRaises(PermissionError):
            self.vault.require_access(entry,purpose="analysis",today=DAY)
        self.vault.modify(entry,status="reviewed",today=DAY)
        self.assertTrue(self.vault.require_access(entry,purpose="analysis",today=DAY)["permitted"])
        with self.assertRaises(PermissionError):
            self.vault.require_access(entry,purpose="training",today=DAY)
        with self.assertRaises(PermissionError):
            self.vault.require_access(entry,purpose="export",today=DAY)
        self.vault.modify(entry,allow_training=True,today=DAY)
        self.assertTrue(self.vault.require_access(entry,purpose="training",today=DAY)["permitted"])

    def test_external_rights_must_be_confirmed_for_training(self):
        entry=self.vault.add_reference(source_url="https://example.org/video",
                                        provenance="human_gbl",today=DAY)
        eff=self.vault.modify(entry,status="reviewed",allow_training=True,today=DAY)
        self.assertFalse(eff["can_train"])
        eff=self.vault.modify(entry,rights_confirmed=True,today=DAY)
        self.assertTrue(eff["can_train"])

    def test_cascading_purge_deletes_derived_local_files_and_metadata(self):
        entry=self.vault.add_file(self.clip,kind="personal_video",today=DAY)
        self.vault.modify(entry,status="reviewed",allow_training=True,today=DAY)
        annotation=self.work/"annot.jsonl"
        annotation.write_text('{"event":"mock"}\n')
        child=self.vault.add_file(annotation,kind="annotation",parent_id=entry,today=DAY)
        self.vault.modify(child,status="reviewed",allow_training=True,today=DAY)
        self.assertTrue(next(r for r in self.vault.list_records(today=DAY)
                             if r["id"]==child)["effective"]["can_train"])
        gone=self.vault.purge(entry)
        self.assertEqual(set(gone),{entry,child})
        self.assertEqual(len(list(self.vault.directory.iterdir())),0)
        self.assertTrue(self.clip.exists())  # external original is user's to control
        registry=json.loads(self.vault.registry_path.read_text())
        self.assertEqual(registry["records"][entry],{"status":"purged"})
        self.assertEqual(registry["records"][child],{"status":"purged"})
        with self.assertRaises(ValueError):
            self.vault.modify(child,allow_training=True,today=DAY)

    def test_parent_disabled_revokes_all_child_permissions(self):
        entry=self.vault.add_file(self.clip,kind="personal_video",today=DAY)
        annot=self.work/"annot.json"
        annot.write_text('{"verified":true}')
        self.vault.modify(entry,status="reviewed",allow_training=True,today=DAY)
        child=self.vault.add_file(annot,kind="annotation",parent_id=entry,today=DAY)
        self.vault.modify(child,status="reviewed",allow_training=True,today=DAY)
        self.assertTrue(next(r for r in self.vault.list_records(today=DAY)
                    if r["id"]==child)["effective"]["can_train"])
        self.vault.modify(entry,status="disabled",today=DAY)
        self.assertFalse(next(r for r in self.vault.list_records(today=DAY)
                    if r["id"]==child)["effective"]["can_train"])

    def test_annotations_inherit_source_provenance_not_default_unknown(self):
        parent=self.vault.add_file(self.clip,kind="personal_video",
                                    provenance="mixed_human_bot",today=DAY)
        annot=self.work/"annot.json"
        annot.write_text('{"event":"example"}')
        child=self.vault.add_file(annot,kind="annotation",
                                  parent_id=parent,today=DAY)
        grandchild=self.vault.add_file(annot,kind="annotation",
                                       parent_id=child,today=DAY)
        records={r["id"]:r for r in self.vault.list_records(today=DAY)}
        self.assertEqual(records[child]["provenance"],"mixed_human_bot")
        self.assertEqual(records[grandchild]["provenance"],"mixed_human_bot")
        self.assertEqual(self.vault.audit_integrity()["failed"],0)

    def test_annotations_cannot_upgrade_unknown_or_mixed_source_to_human(self):
        ann=self.work/"annotation.jsonl"
        ann.write_text("{}\\n")
        for source_kind in ("unknown","mixed_human_bot"):
            with self.subTest(source_kind=source_kind):
                parent=self.vault.add_file(self.clip,kind="personal_video",
                                           provenance=source_kind,today=DAY)
                with self.assertRaisesRegex(ValueError,"provenance must match parent"):
                    self.vault.add_file(ann,kind="annotation",
                           parent_id=parent,provenance="human_gbl",today=DAY)
        self.assertEqual(len(self.vault.list_records(today=DAY)),2)

    def test_prior_mismatched_annotation_denied_even_after_opt_in(self):
        parent=self.vault.add_file(self.clip,kind="personal_video",
                                    provenance="mixed_human_bot",today=DAY)
        ann=self.work/"review.json"
        ann.write_text('{"event":"reviewed"}')
        child=self.vault.add_file(ann,kind="annotation",parent_id=parent,today=DAY)
        self.vault.modify(parent,status="reviewed",allow_training=True,today=DAY)
        self.vault.modify(child,status="reviewed",allow_training=True,today=DAY)
        self.vault.require_access(child,purpose="training",today=DAY)
        payload=json.loads(self.vault.registry_path.read_text())
        payload["records"][child]["provenance"]="human_gbl"
        self.vault.registry_path.write_text(json.dumps(payload))
        record=next(r for r in self.vault.list_records(today=DAY)
                    if r["id"]==child)
        self.assertFalse(record["effective"]["can_analyze"])
        self.assertFalse(record["effective"]["can_train"])
        with self.assertRaises(PermissionError):
            self.vault.require_access(child,purpose="training",today=DAY)
        states={r["id"]:r["integrity"] for r in
                self.vault.audit_integrity()["records"]}
        self.assertEqual(states[parent],"verified")
        self.assertEqual(states[child],"invalid_ancestor")

    def test_matching_explicit_annotation_provenance_remains_allowed(self):
        root=self.vault.add_file(self.clip,kind="personal_video",
                                  provenance="human_gbl",today=DAY)
        ann=self.work/"matching.json"
        ann.write_text("{}")
        child=self.vault.add_file(ann,kind="annotation",parent_id=root,
                                   provenance="human_gbl",today=DAY)
        self.assertEqual(next(r["provenance"] for r in
                self.vault.list_records(today=DAY) if r["id"]==child),"human_gbl")

    def test_expiry_purges_raw_and_derived(self):
        entry=self.vault.add_file(self.clip,kind="personal_video",keep_days=1,today=DAY)
        annot=self.work/"annot.jsonl"
        annot.write_text("{}\n")
        child=self.vault.add_file(annot,kind="annotation",parent_id=entry,today=DAY)
        self.assertEqual(self.vault.purge_expired(today=DAY),[])
        self.assertEqual(set(self.vault.purge_expired(today=DAY+timedelta(days=1))),
                         {entry,child})
        self.assertEqual(self.vault.purge_expired(today=DAY+timedelta(days=2)),[])

    def test_vault_cannot_be_created_inside_code_repo(self):
        with self.assertRaisesRegex(ValueError,"outside the Git repository"):
            EvidenceVault(REPO_ROOT/"private-test-folder")

    def test_annotation_must_link_source(self):
        ann=self.work/"an.jsonl"
        ann.write_text("{}\n")
        with self.assertRaisesRegex(ValueError,"parent"):
            self.vault.add_file(ann,kind="annotation",today=DAY)

    def test_external_rights_without_training_permission_not_training(self):
        entry=self.vault.add_reference(source_url="https://example.org/watch",
                         provenance="mixed_human_bot",rights_confirmed=True,today=DAY)
        effective=self.vault.modify(entry,status="reviewed",today=DAY)
        self.assertFalse(effective["can_train"])

    def test_verified_hash_required_even_when_consent_is_granted(self):
        entry=self.vault.add_file(self.clip,kind="personal_video",today=DAY)
        self.vault.modify(entry,status="reviewed",allow_training=True,today=DAY)
        self.vault.require_access(entry,purpose="training",today=DAY)
        stored=self.vault.list_records(today=DAY)[0]["file_key"]
        (self.vault.directory/stored).write_bytes(b"changed after approval")
        with self.assertRaisesRegex(PermissionError,"integrity"):
            self.vault.require_access(entry,purpose="analysis",today=DAY)
        with self.assertRaisesRegex(PermissionError,"integrity"):
            self.vault.require_access(entry,purpose="training",today=DAY)
        self.assertEqual(self.vault.audit_integrity()["records"][0]["integrity"],
                         "changed")

    def test_missing_file_and_ancestor_fail_closed(self):
        entry=self.vault.add_file(self.clip,kind="personal_video",today=DAY)
        annot=self.work/"ann.jsonl"
        annot.write_text("{}\n")
        child=self.vault.add_file(annot,kind="annotation",parent_id=entry,today=DAY)
        self.vault.modify(entry,status="reviewed",today=DAY)
        self.vault.modify(child,status="reviewed",today=DAY)
        source_key=next(x["file_key"] for x in self.vault.list_records(today=DAY)
                        if x["id"]==entry)
        (self.vault.directory/source_key).unlink()
        with self.assertRaisesRegex(PermissionError,"integrity"):
            self.vault.require_access(child,purpose="analysis",today=DAY)
        audit={r["id"]:r["integrity"] for r in self.vault.audit_integrity()["records"]}
        self.assertEqual(audit[entry],"missing_or_unsafe")
        self.assertEqual(audit[child],"invalid_ancestor")
        with self.assertRaisesRegex(PermissionError,"integrity"):
            self.vault.add_file(annot,kind="annotation",parent_id=entry,today=DAY)

    def test_metadata_only_reference_and_purged_tombstone_audit(self):
        entry=self.vault.add_reference(source_url="https://example.org/review",
              provenance="human_gbl",today=DAY)
        self.vault.modify(entry,status="reviewed",today=DAY)
        self.vault.require_access(entry,purpose="analysis",today=DAY)
        self.assertEqual(self.vault.audit_integrity()["records"][0]["integrity"],
                         "metadata_only")
        self.vault.purge(entry)
        audit=self.vault.audit_integrity()
        self.assertEqual(audit["records"][0]["integrity"],"purged")
        self.assertEqual(audit["failed"],0)

    def test_symlinked_vault_root_is_not_allowed(self):
        target=self.work/"actual"
        target.mkdir()
        link=self.work/"symlink-private"
        link.symlink_to(target)
        with self.assertRaisesRegex(ValueError,"symlink"):
            EvidenceVault(link)

    def test_precreated_files_symlink_is_rejected(self):
        root=self.work/"redirected-vault"
        root.mkdir()
        external=self.work/"external-files"
        external.mkdir()
        (root/"files").symlink_to(external,target_is_directory=True)
        with self.assertRaisesRegex(ValueError,"Symlink evidence files"):
            EvidenceVault(root)
        self.assertEqual(list(external.iterdir()),[])

    def test_swapped_files_symlink_is_rejected_on_import(self):
        external=self.work/"external-files-swap"
        external.mkdir()
        self.vault.directory.rmdir()
        self.vault.directory.symlink_to(external,target_is_directory=True)
        with self.assertRaisesRegex(ValueError,"Unsafe evidence files"):
            self.vault.add_file(self.clip,kind="personal_video",today=DAY)
        self.assertEqual(list(external.iterdir()),[])

    def test_prevent_symlink_source_import(self):
        link=self.work/"link.mp4"
        link.symlink_to(self.clip)
        with self.assertRaisesRegex(ValueError,"regular non-symlink"):
            self.vault.add_file(link,kind="personal_video",today=DAY)


if __name__=="__main__":
    unittest.main()

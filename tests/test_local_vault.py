import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from countercurrent.local_vault import Vault, PROJECT


class PrivateEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        self.src=self.root/"recording.mp4"
        self.src.write_bytes(b"fictional video fixture, not a real person")
        self.derived=self.root/"events.jsonl"
        self.derived.write_text('{"source":"example"}\n')
        self.now=datetime(2026,10,9,tzinfo=timezone.utc)

    def tearDown(self):
        self.temp.cleanup()

    def add_recording(self, vault, **kwargs):
        return vault.add(self.src,kind="recording",origin="private_human",
                rights="user_provided_with_rights",permission_confirmed=True,
                now=self.now,**kwargs)

    def test_default_recording_retention_and_hash(self):
        with Vault(self.root/"vault") as v:
            asset=self.add_recording(v)
            row=v.records()[0]
            self.assertEqual(row["id"],asset)
            self.assertEqual(row["origin"],"private_human")
            self.assertEqual((datetime.fromisoformat(row["expires"])-self.now).days,30)
            self.assertEqual(row["sha256"],__import__("hashlib").sha256(self.src.read_bytes()).hexdigest())
            self.assertNotEqual(row["id"],self.src.name)
            self.assertFalse((v.root/self.src.name).exists())

    def test_consent_required_and_external_sources_need_rights_and_url(self):
        with Vault(self.root/"vault") as v:
            with self.assertRaisesRegex(ValueError,"confirmation"):
                v.add(self.src,kind="recording",origin="private_human",
                      rights="user_provided_with_rights")
            with self.assertRaisesRegex(ValueError,"provenance"):
                v.add(self.derived,kind="external",origin="human_community",
                      rights="source_license",permission_confirmed=True)
            with self.assertRaisesRegex(ValueError,"HTTPS"):
                v.add(self.derived,kind="external",origin="human_community",
                      rights="source_license",permission_confirmed=True,url="http://somewhere.test")

    def test_private_rec_and_derived_deleted_together(self):
        with Vault(self.root/"vault") as v:
            original=self.add_recording(v)
            child=v.add(self.derived,kind="derived",origin="private_human",
                        parent=original,rights="user_provided_with_rights",
                        permission_confirmed=True,now=self.now)
            self.assertEqual(len(v.records()),2)
            self.assertEqual(v.delete(original),2)
            self.assertEqual(v.records(),[])
            self.assertFalse(any(v.items.iterdir()))

    def test_retention_prune_is_explicit_not_automatic(self):
        with Vault(self.root/"vault") as v:
            asset=self.add_recording(v,days=3)
            self.assertEqual(len(v.records()),1)
            self.assertEqual(v.prune(now=self.now+timedelta(days=2)),0)
            self.assertEqual(v.prune(now=self.now+timedelta(days=4)),1)
            self.assertEqual(v.records(),[])

    def test_keep_forever_is_opt_in(self):
        with Vault(self.root/"vault") as v:
            self.add_recording(v,forever=True)
            self.assertIsNone(v.records()[0]["expires"])
            self.assertEqual(v.prune(now=self.now+timedelta(days=10000)),0)

    def test_reject_invalid_retention(self):
        with Vault(self.root/"vault") as v:
            with self.assertRaisesRegex(ValueError,"Invalid retention"):
                self.add_recording(v,days=-10)

    def test_private_vault_cannot_live_in_source_checkout(self):
        with self.assertRaisesRegex(ValueError,"outside Git|inside Git|cannot live"):
            Vault(PROJECT/"private")

    def test_external_provenance_retained_and_source_not_downloaded(self):
        with Vault(self.root/"vault") as v:
            uid=v.add(self.derived,kind="external",origin="human_community",
                      rights="source_license",permission_confirmed=True,
                      url="https://example.org/permissioned-sample",now=self.now)
            self.assertEqual(v.records()[0]["id"],uid)
            self.assertEqual(v.records()[0]["url"],"https://example.org/permissioned-sample")
            self.assertEqual(v.records()[0]["origin"],"human_community")

    def test_derived_cannot_use_expired_parent(self):
        with Vault(self.root/"vault") as v:
            uid=self.add_recording(v,days=1)
            with self.assertRaisesRegex(ValueError,"expired source"):
                v.add(self.derived,kind="derived",origin="private_human",
                    rights="user_provided_with_rights",permission_confirmed=True,
                    parent=uid,now=self.now+timedelta(days=5))

    def test_vault_index_survives_restart(self):
        location=self.root/"vault"
        with Vault(location) as v:
            key=self.add_recording(v)
        with Vault(location) as v:
            self.assertEqual(v.records()[0]["id"],key)
            self.assertEqual(v.delete(key),1)


if __name__=="__main__":
    unittest.main()

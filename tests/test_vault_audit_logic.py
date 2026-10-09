import io
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
from countercurrent.vault_audit import audit_vault


class VaultAuditLogicTests(unittest.TestCase):
    def test_hash_matches_and_detects_mismatch(self):
        vault = MagicMock()
        vault._read.return_value = {"records": {
            "one": {"status": "reviewed", "kind": "personal_video",
                    "digest": "00" * 32, "file_key": "one.mp4",
                    "parent_id": None}}}
        vault._stored_path.return_value.open.return_value.__enter__.return_value = io.BytesIO(b"sample")
        with patch.object(Path, "is_file", return_value=True), patch.object(Path, "is_dir", return_value=True), patch("countercurrent.vault_audit.EvidenceVault", return_value=vault):
            result = audit_vault("/unused")
        self.assertEqual(result["records"][0]["integrity"], "changed")


if __name__ == "__main__":
    unittest.main()

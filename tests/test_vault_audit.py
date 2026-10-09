import unittest
from countercurrent.vault_audit import GOOD


class VaultAuditTests(unittest.TestCase):
    def test_healthy_states_are_explicit(self):
        self.assertEqual(GOOD, {"verified", "metadata_only"})


if __name__ == "__main__":
    unittest.main()

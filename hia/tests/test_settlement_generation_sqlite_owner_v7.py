"""Bounded ordinary acceptance for the additive existing-journal ABI carrier."""
from pathlib import Path
import tempfile
import unittest

from hia.platform.generation_sqlite_owner_v7.qualify import run


class GenerationSqliteOwnerV7NormalTests(unittest.TestCase):
    def test_actual_existing_journal_and_original_public_updates(self):
        with tempfile.TemporaryDirectory(prefix="m12-owner-v7-normal-") as name:
            receipt = run(Path(name).resolve() / "normal")
            self.assertEqual(receipt["status"], "PASS")
            self.assertEqual(len(receipt["cases"]), 4)
            self.assertEqual(receipt["native_invocations"], 52)
            self.assertTrue(receipt["original_public_bind_cancel_parity"])
            self.assertTrue(receipt["direct_selfhost_observed_streams_equal"])
            self.assertFalse(receipt["production_node_qualified"])
            self.assertFalse(receipt["rust_owner_retired"])


if __name__ == "__main__":
    unittest.main()

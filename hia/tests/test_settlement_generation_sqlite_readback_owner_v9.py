"""Ordinary physical readback and original public value comparison."""
import os
from pathlib import Path
import sys
import tempfile
import unittest

from hia.platform.generation_sqlite_readback_owner_v9.qualify import run


class GenerationSqliteReadbackOwnerV9NormalTests(unittest.TestCase):
    def test_physical_closed_history_and_complete_original_public_value(self):
        selected = os.environ.get("HIA_GENERATION_READBACK_OWNER_V9_EVIDENCE")
        runner = os.environ.get("RUNNER_TEMP")
        if selected:
            output = Path(selected)
        elif runner:
            output = Path(runner) / "hia-observations" / "generation-sqlite-readback-owner-v9"
        else:
            output = Path(tempfile.mkdtemp(prefix="m12-readback-owner-v9-normal-")) / "normal"
        if not output.is_absolute():
            raise ValueError("Readback owner v9 evidence directory must be absolute")
        print("Retained generation readback owner v9 evidence: " + str(output),
              file=sys.stderr, flush=True)
        receipt = run(output)
        self.assertEqual(receipt["status"], "NORMAL_PHYSICAL_READBACK_PASS")
        self.assertEqual(receipt["native_invocations"], 76)
        self.assertEqual(len(receipt["cases"]), 18)
        self.assertEqual(receipt["complete_original_fields"], 9)
        self.assertTrue(receipt["unknown_query_after_complete_history"])
        self.assertTrue(receipt["observed_backend_response_streams_equal"])
        self.assertFalse(receipt["currentness_or_recovery_authority"])
        self.assertFalse(receipt["rust_owner_retired"])


if __name__ == "__main__":
    unittest.main()

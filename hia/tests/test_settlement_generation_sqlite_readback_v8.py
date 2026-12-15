"""Complete original public readback fields versus the normal HIA v8 core."""
import os
from pathlib import Path
import sys
import tempfile
import unittest

from hia.platform.generation_sqlite_readback_v8.qualify import qualify


class GenerationSqliteReadbackV8Tests(unittest.TestCase):
    def test_complete_normal_public_readback_fields_on_both_native_backends(self):
        selected = os.environ.get("HIA_GENERATION_READBACK_V8_EVIDENCE")
        runner = os.environ.get("RUNNER_TEMP")
        if selected:
            output = Path(selected)
        elif runner:
            output = Path(runner) / "hia-observations" / "generation-sqlite-readback-v8"
        else:
            output = Path(tempfile.mkdtemp(prefix="trnm-generation-readback-v8-")) / "qualification"
        if not output.is_absolute():
            raise ValueError("HIA_GENERATION_READBACK_V8_EVIDENCE must be absolute")
        print("Retained generation readback core v8 evidence: " + str(output), file=sys.stderr, flush=True)
        proof = qualify(output)
        self.assertEqual(proof["status"], "NORMAL_CORE_PASS")
        self.assertEqual((proof["normal_cases"], proof["native_calls"], proof["complete_original_fields"]),
                         (18, 36, 9))
        self.assertEqual(proof["original_public_reobservations"], 1)
        self.assertTrue(proof["fresh_original_public_reference"])
        self.assertTrue(proof["source_unchanged"])
        self.assertEqual(set(proof["native_builds"]), {"selfhost", "direct"})
        self.assertFalse(proof["full_public_api_migrated"])
        self.assertFalse(proof["native_sqlite_snapshot_owner"])
        self.assertFalse(proof["live_recovery_fence_authorization"])
        self.assertFalse(proof["all_error_equivalence"])
        self.assertFalse(proof["runtime_host_business_proxy"])


if __name__ == "__main__":
    unittest.main()

"""Normal actual public prepare versus the HIA make core and real Node owner."""
import os
from pathlib import Path
import sys
import tempfile
import unittest

from hia.platform.generation_sqlite_prepare_v10.qualify import qualify


class GenerationSqlitePrepareV10Tests(unittest.TestCase):
    def test_original_public_prepare_and_replay_with_actual_node_owner(self):
        selected = os.environ.get("HIA_GENERATION_PREPARE_V10_EVIDENCE")
        runner = os.environ.get("RUNNER_TEMP")
        output = (Path(selected) if selected else
                  Path(runner) / "hia-observations" / "generation-sqlite-prepare-v10" if runner else
                  Path(tempfile.mkdtemp(prefix="trnm-generation-prepare-v10-")) / "normal")
        if not output.is_absolute():
            raise ValueError("HIA_GENERATION_PREPARE_V10_EVIDENCE must be absolute")
        print("Retained generation prepare make v10 evidence: " + str(output), file=sys.stderr, flush=True)
        proof = qualify(output)
        self.assertEqual(proof["status"], "NORMAL_CORE_PASS")
        self.assertEqual(set(proof["backends"]), {"selfhost", "direct"})
        self.assertEqual((proof["normal_cases_per_backend"], proof["backend_case_executions"]),
                         (8, 16))
        self.assertEqual((proof["native_make_calls"], proof["native_validation_calls"],
                          proof["native_calls"]), (44, 32, 76))
        self.assertEqual(proof["original_public_prepare_calls"], 16)
        self.assertEqual(proof["actual_node_owner_calls"], 28)
        self.assertEqual(proof["complete_original_fields"], 9)
        self.assertTrue(proof["fresh_original_public_reference"])
        self.assertTrue(proof["source_unchanged"])
        self.assertFalse(proof["full_public_api_migrated"])
        self.assertFalse(proof["node_owner_migrated"])
        self.assertFalse(proof["sqlite_physical_carrier_migrated"])
        self.assertFalse(proof["host_prepare_decision_proxy"])
        self.assertFalse(proof["live_recovery_fence_qualified"])
        self.assertFalse(proof["all_error_equivalence"])
        self.assertFalse(proof["production_activation"])


if __name__ == "__main__":
    unittest.main()

"""Normal HIA physical prepare/Replay with the actual external Node owner."""
import os
from pathlib import Path
import sys
import tempfile
import unittest

from hia.platform.generation_sqlite_prepare_owner_v12.qualify import qualify


class GenerationSqlitePrepareOwnerV12Tests(unittest.TestCase):
    def test_original_public_prepare_and_replay_with_physical_hia_owner(self):
        selected = os.environ.get("HIA_GENERATION_PREPARE_OWNER_V12_EVIDENCE")
        runner = os.environ.get("RUNNER_TEMP")
        output = (Path(selected) if selected else
                  Path(runner) / "hia-observations" / "generation-sqlite-prepare-owner-v12" if runner else
                  Path(tempfile.mkdtemp(prefix="trnm-generation-prepare-owner-v12-")) / "normal")
        if not output.is_absolute():
            raise ValueError("HIA_GENERATION_PREPARE_OWNER_V12_EVIDENCE must be absolute")
        print("Retained generation prepare physical owner v12 evidence: " + str(output),
              file=sys.stderr, flush=True)
        proof = qualify(output)
        self.assertEqual(proof["status"], "NORMAL_OWNER_PASS")
        self.assertEqual(set(proof["profiles"]), {
            "selfhost-plain", "selfhost-observed", "direct-plain", "direct-observed"})
        self.assertEqual((proof["normal_cases_per_profile"], proof["profile_case_executions"]),
                         (8, 32))
        self.assertEqual((proof["native_owner_calls"], proof["native_validation_calls"],
                          proof["native_calls"]), (32, 32, 64))
        self.assertEqual(proof["original_public_prepare_calls"], 32)
        self.assertEqual(proof["actual_node_owner_calls"], 56)
        self.assertEqual((proof["provider_traces"], proof["observed_node_callback_prefixes"]),
                         (16, 28))
        self.assertEqual(proof["complete_original_fields"], 9)
        self.assertTrue(proof["fresh_original_public_reference"])
        self.assertTrue(proof["source_unchanged"])
        self.assertTrue(proof["plain_observed_hia_text_equal"])
        self.assertTrue(proof["sqlite_physical_carrier_migrated"])
        self.assertFalse(proof["full_public_api_migrated"])
        self.assertFalse(proof["node_owner_migrated"])
        self.assertFalse(proof["host_prepare_decision_proxy"])
        self.assertFalse(proof["live_recovery_fence_qualified"])
        self.assertFalse(proof["all_error_equivalence"])
        self.assertFalse(proof["production_activation"])


if __name__ == "__main__":
    unittest.main()

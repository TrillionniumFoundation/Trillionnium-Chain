"""Physical GP21 fence with original Node callbacks and actual SQLite locks."""
import os
from pathlib import Path
import sys
import tempfile
import unittest

from hia.platform.generation_sqlite_fenced_prepare_v21.qualify import qualify


class GenerationSqliteFencedPrepareV21Tests(unittest.TestCase):
    def test_original_prepare_replay_and_fence_refusal_without_side_effects(self):
        selected = os.environ.get("HIA_GENERATION_FENCED_PREPARE_V21_EVIDENCE")
        runner = os.environ.get("RUNNER_TEMP")
        output = (Path(selected) if selected else
                  Path(runner) / "hia-observations/generation-sqlite-fenced-prepare-v21" if runner else
                  Path(tempfile.mkdtemp(prefix="trnm-generation-fenced-prepare-v21-")) / "normal")
        if not output.is_absolute():
            raise ValueError("HIA_GENERATION_FENCED_PREPARE_V21_EVIDENCE must be absolute")
        print("Retained V21 fence evidence: " + str(output), file=sys.stderr, flush=True)
        result = qualify(output)
        self.assertEqual(result["status"], "FENCED_PREPARE_PASS")
        self.assertEqual(set(result["profiles"]), {
            "selfhost-plain", "selfhost-observed", "direct-plain", "direct-observed"})
        self.assertEqual((result["normal_cases_per_profile"], result["profile_case_executions"]), (8, 32))
        self.assertEqual((result["refusal_cases_per_profile"], result["refusal_native_owner_calls"]), (7, 28))
        self.assertEqual((result["native_owner_calls"], result["native_validation_calls"]), (32, 32))
        self.assertEqual(result["original_public_prepare_calls"], 32)
        self.assertEqual(result["actual_node_owner_calls"], 56)
        self.assertEqual(result["complete_original_fields"], 9)
        self.assertTrue(result["source_unchanged"])
        self.assertTrue(result["plain_observed_hia_text_equal"])
        self.assertTrue(result["physical_held_transaction_fence_qualified"])
        self.assertTrue(result["original_with_recovery_fence_v3"])
        self.assertFalse(result["caller_expected_is_authentication"])
        self.assertFalse(result["durable_witness_cas_integrated"])
        self.assertFalse(result["node_owner_migrated"])
        self.assertFalse(result["live_recovery_fence_qualified"])
        self.assertFalse(result["production_activation"])


if __name__ == "__main__":
    unittest.main()

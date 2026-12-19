"""Exercise the real candidate/reference source domains in the Worker shard."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from hia.platform.worker_private_consumer_source_v2 import contract as c, qualify


class WorkerPrivateConsumerSourceV2Qualification(unittest.TestCase):
    def test_real_reference_reproduction_and_process_free_readback(self):
        selected = os.environ.get("HIA_PRIVATE_SOURCE_V2_EVIDENCE")
        output = (Path(selected).resolve() if selected else
                  Path(tempfile.mkdtemp(prefix="trnm-private-source-v2-")) / "qualification")
        proof = qualify.qualify(output)
        self.assertEqual(proof["status"], "PASS")
        self.assertTrue(proof["candidate_reference_both_unchanged"])
        self.assertEqual(proof["reference_commit"], c.REFERENCE_COMMIT)
        self.assertEqual(proof["historical_source_union_count"], 231)
        self.assertEqual(len(proof["controls"]), 20)
        self.assertEqual(proof["reference_reproduction"]["archive"], c.STATIC_ARCHIVE)
        self.assertEqual(proof["reference_reproduction"]["source_count"], 360)
        for name in ("worker_runtime_selection", "worker_error_abi_equivalence",
                     "clock_unwind_poisoning_equivalence", "original_full_test_suite_executed",
                     "ptrace_invoked", "production_activation"):
            self.assertFalse(proof["scope"][name], name)
        with patch("subprocess.run", side_effect=AssertionError("readback started a process")), \
                patch("subprocess.Popen", side_effect=AssertionError("readback started a process")):
            self.assertEqual(qualify.readback(output), proof)


if __name__ == "__main__":
    unittest.main()

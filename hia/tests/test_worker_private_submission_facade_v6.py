"""Require genuine complete results through all three private safe entry points."""
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile
import unittest

from hia.platform.worker_private_submission_facade_v6.qualify import qualify


class WorkerPrivateSubmissionFacadeV6Tests(unittest.TestCase):
    def test_complete_entries_and_owned_error_boundary(self):
        configured = os.environ.get("HIA_WORKER_PRIVATE_SUBMISSION_FACADE_V6_EVIDENCE")
        parent = (Path(configured).resolve() if configured else
                  Path(tempfile.mkdtemp(prefix="trnm-private-submission-facade-v6-")))
        parent.mkdir(parents=True, exist_ok=True)
        source = Path(__file__).resolve()
        before = sha256(source.read_bytes()).hexdigest()
        evidence = parent / "qualification"
        try:
            result = qualify(evidence)
        finally:
            after = sha256(source.read_bytes()).hexdigest()
            (parent / "unittest-entry.json").write_text(json.dumps({
                "module": str(source), "source_before": before, "source_after": after,
                "evidence": str(evidence), "retained_on_success_and_failure": True,
                "production_activation": False,
            }, sort_keys=True, indent=2) + "\n")
        self.assertEqual(before, after)
        self.assertEqual(result["status"], "PASS")
        self.assertTrue(result["source_unchanged"])
        self.assertEqual(result["paired_histories"], 68)
        self.assertEqual(result["complete_original_function_pairs"], 77)
        self.assertEqual(len(result["caller_compile_fail_controls"]), 3)
        self.assertTrue(result["actual_poison_guard_factory_observation"]
                        ["selected_automatic_error_allocation_guard_equal"])
        self.assertFalse(result["whole_worker_native"])
        self.assertFalse(result["production_activation"])


if __name__ == "__main__":
    unittest.main()

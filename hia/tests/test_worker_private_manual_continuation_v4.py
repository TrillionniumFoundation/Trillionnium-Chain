"""Run complete raw/typed continuations with genuine live error factories."""
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile
import unittest

from hia.platform.worker_private_manual_continuation_v4.qualify import qualify


class WorkerPrivateManualContinuationV4Tests(unittest.TestCase):
    def test_complete_raw_typed_continuations_and_real_poison_guard(self):
        configured = os.environ.get("HIA_WORKER_PRIVATE_MANUAL_CONTINUATION_V4_EVIDENCE")
        parent = (Path(configured).resolve() if configured else
                  Path(tempfile.mkdtemp(prefix="trnm-private-manual-continuation-v4-")))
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
        self.assertEqual(result["paired_histories"], 43)
        self.assertEqual(result["complete_original_function_pairs"], 52)
        self.assertFalse(result["whole_worker_native"])
        self.assertFalse(result["production_activation"])


if __name__ == "__main__":
    unittest.main()

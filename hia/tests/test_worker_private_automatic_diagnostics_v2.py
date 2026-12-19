"""Complete ordinary replay and genuine typed-error v2 consumer qualification."""
import os
from pathlib import Path
import tempfile
import unittest

from hia.platform.worker_private_automatic_submission_v2.qualify_replay import qualify


class WorkerAutomaticDiagnosticsV2(unittest.TestCase):
    def test_unchanged_original_replay_and_complete_genuine_serde_errors(self):
        configured = os.environ.get("HIA_WORKER_AUTOMATIC_DIAGNOSTIC_V2_EVIDENCE")
        if configured:
            output = Path(configured)
        else:
            output = Path(tempfile.mkdtemp(prefix="trnm-automatic-diagnostic-v2-")) / "qualification"
        result = qualify(output)
        self.assertEqual(result["status"], "PASS")
        self.assertTrue(result["source_unchanged"])
        self.assertTrue(result["differential"]["genuine_serde_downcasts"])
        self.assertFalse(result["complete_filesystem_owner"])
        self.assertFalse(result["production_dispatch_changed"])


if __name__ == "__main__":
    unittest.main()

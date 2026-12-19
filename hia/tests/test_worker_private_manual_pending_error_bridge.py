"""Run the complete sealed manual Pending error qualification."""
from pathlib import Path
import os
import tempfile
import unittest

from hia.platform.worker_private_manual_pending_error_bridge.qualify import qualify


class TestWorkerPrivateManualPendingErrorBridge(unittest.TestCase):
    def test_genuine_errors_from_actual_manual_and_poisoned_owner_loans(self):
        supplied = os.environ.get("HIA_WORKER_MANUAL_PENDING_ERROR_BRIDGE_EVIDENCE")
        root = Path(supplied).resolve() if supplied else Path(tempfile.mkdtemp(
            prefix="trnm-worker-manual-pending-error-evidence-"))
        root.mkdir(parents=True, exist_ok=True)
        result = qualify(root / "gate", root / "target")
        self.assertEqual(result["status"], "PASS")
        self.assertTrue(result["source_unchanged"])
        self.assertEqual(result["observations"]["complete_original_native_normal_error_pairs"], 54)
        self.assertEqual(result["observations"]["separate_poisoned_owner_original_error_pairs"], 2)


if __name__ == "__main__":
    unittest.main()

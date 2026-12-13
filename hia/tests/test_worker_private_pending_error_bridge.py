"""Actual borrowed-Pending qualification of genuine owned error types."""
from pathlib import Path
import os
import tempfile
import unittest

from hia.platform.worker_private_pending_error_bridge.qualify import qualify


class WorkerPrivatePendingErrorBridge(unittest.TestCase):
    def test_actual_live_pending_genuine_errors_and_custody(self):
        retained = os.environ.get("HIA_WORKER_PRIVATE_PENDING_ERROR_BRIDGE_EVIDENCE")
        if retained:
            root = Path(retained).resolve()
            root.mkdir(parents=True, exist_ok=False)
        else:
            root = Path(tempfile.mkdtemp(prefix="worker-private-pending-error-"))
        result = qualify(root / "gate", root / "target")
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["execution"]["passed"], 21)
        self.assertEqual(result["observations"]["complete_original_native_error_pairs"], 17992)
        self.assertEqual(len(result["ownership_compile_refusals"]), 5)
        self.assertFalse(result["worker_consumer_selected"])
        self.assertFalse(result["ptrace_invoked"])


if __name__ == "__main__":
    unittest.main()

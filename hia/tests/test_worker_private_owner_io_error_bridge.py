"""Actual complete-owner qualification for genuine std/rustix I/O errors."""
from pathlib import Path
import os
import tempfile
import unittest

from hia.platform.worker_private_owner_io_error_bridge.qualify import qualify


class WorkerPrivateOwnerIoErrorBridge(unittest.TestCase):
    def test_complete_native_owner_genuine_io_error_bridge(self):
        retained = os.environ.get("HIA_WORKER_PRIVATE_OWNER_IO_ERROR_BRIDGE_EVIDENCE")
        if retained:
            root = Path(retained).resolve()
            root.mkdir(parents=True, exist_ok=False)
            result = qualify(root / "gate", root / "target")
        else:
            with tempfile.TemporaryDirectory(prefix="worker-private-owner-io-error-") as raw:
                root = Path(raw)
                result = qualify(root / "gate", root / "target")
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["execution"]["passed"], 5)
        self.assertEqual(result["observations"]["complete_owner_pairs"], 48)
        self.assertFalse(result["worker_consumer_selected"])


if __name__ == "__main__":
    unittest.main()

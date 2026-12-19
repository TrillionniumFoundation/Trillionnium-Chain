"""Retained ordinary qualification of the live owned Serde/Anyhow boundary."""
import os
from pathlib import Path
import tempfile
import unittest

from hia.platform.worker_private_owner_error_bridge.qualify import qualify


class WorkerPrivateOwnerErrorBridge(unittest.TestCase):
    def test_complete_static_owner_live_json_errors(self):
        configured = os.environ.get("HIA_WORKER_PRIVATE_OWNER_ERROR_BRIDGE_EVIDENCE")
        if configured:
            root = Path(configured).resolve()
            root.mkdir(parents=True, exist_ok=True)
            result = qualify(root / "qualification", root / "cargo-target")
            self.assertEqual(result["status"], "PASS")
        else:
            with tempfile.TemporaryDirectory(prefix="trnm-private-owner-error-") as temporary:
                root = Path(temporary)
                result = qualify(root / "qualification", root / "cargo-target")
                self.assertEqual(result["status"], "PASS")


if __name__ == "__main__":
    unittest.main()

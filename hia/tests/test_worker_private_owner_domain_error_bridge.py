"""Actual complete-owner qualification for genuine domain/UTF-8 errors."""
from pathlib import Path
import os
import tempfile
import unittest

from hia.platform.worker_private_owner_domain_error_bridge.qualify import qualify


class WorkerPrivateOwnerDomainErrorBridge(unittest.TestCase):
    def test_complete_native_owner_genuine_domain_error_bridge(self):
        retained = os.environ.get("HIA_WORKER_PRIVATE_OWNER_DOMAIN_ERROR_BRIDGE_EVIDENCE")
        if retained:
            root = Path(retained).resolve()
            root.mkdir(parents=True, exist_ok=False)
            result = qualify(root / "gate", root / "target")
        else:
            with tempfile.TemporaryDirectory(prefix="worker-private-owner-domain-error-") as raw:
                root = Path(raw)
                result = qualify(root / "gate", root / "target")
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["execution"]["passed"], 5)
        self.assertEqual(result["observations"]["complete_owner_pairs"], 690)
        self.assertFalse(result["worker_consumer_selected"])


if __name__ == "__main__":
    unittest.main()

"""Retain the actual versioned poison factory and normal-error broad gate."""
from pathlib import Path
import os
import tempfile
import unittest

from hia.platform.worker_private_automatic_poison_error_bridge.qualify import qualify


class WorkerAutomaticPoisonErrorBridge(unittest.TestCase):
    def test_live_poison_factory_and_frozen_normal_errors(self):
        supplied = os.environ.get("HIA_AUTOMATIC_V5_POISON_ERROR_EVIDENCE")
        root = Path(supplied) if supplied else Path(tempfile.mkdtemp(prefix="hia-automatic-v5-poison-error-"))
        root.mkdir(parents=True, exist_ok=True)
        result = qualify(root / "qualification", root / "target")
        self.assertEqual(result["status"], "PASS")
        self.assertTrue(result["source_unchanged"])
        self.assertEqual(result["execution"]["passed"], 22)
        self.assertEqual(result["observations"]["complete_original_native_error_pairs"], 17992)
        self.assertEqual(result["observations"]["separate_poisoned_owner_original_error_pairs"], 3)


if __name__ == "__main__":
    unittest.main()

"""Actual final C/C++ composition of the unchanged pure ingress updater."""
import os
from pathlib import Path
import tempfile
import unittest

from hia.platform.worker_ingress_flush_update_static_v1.qualify import qualify


class WorkerIngressFlushUpdateStaticV1(unittest.TestCase):
    def test_actual_final_consumers_and_original_operation(self):
        configured = os.environ.get("TRNM_INGRESS_FLUSH_STATIC_V1_EVIDENCE")
        if configured:
            output = Path(configured)
        else:
            temporary = tempfile.TemporaryDirectory(prefix="trnm-ingress-flush-static-v1-")
            self.addCleanup(temporary.cleanup)
            output = Path(temporary.name) / "evidence"
        result = qualify(output)
        self.assertEqual(result["status"], "PASS")
        self.assertTrue(result["source_unchanged"])
        self.assertEqual(len(result["consumers"]), 4)


if __name__ == "__main__":
    unittest.main()

"""Actual same-read UTF-8 owners and genuine original error consumers."""
from pathlib import Path
import os
import tempfile
import unittest

from hia.platform.worker_journal_ingress_snapshot_v3 import qualify


class IngressSnapshotV3(unittest.TestCase):
    def test_actual_same_read_ownership_and_original_error_factories(self):
        selected = os.environ.get("TRNM_INGRESS_SNAPSHOT_V3_EVIDENCE")
        output = Path(selected) if selected else Path(tempfile.mkdtemp(prefix="trnm-ingress-v3-")) / "run"
        original = os.environ.get("TRNM_INGRESS_SNAPSHOT_V3_ORIGINAL_EVIDENCE")
        result = qualify.qualify(output, original)
        self.assertEqual(result["status"], "PASS")
        self.assertTrue(result["source_unchanged"])
        self.assertEqual(len(result["rust_test_roster"]), 7)
        self.assertEqual(len(result["ownership_compile_refusals"]), 16)

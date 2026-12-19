"""Real safe-owner and owned-Serde consumers of the unchanged native v2 image."""
from pathlib import Path
import os
import tempfile
import unittest

from hia.platform.worker_journal_ingress_snapshot_v2 import qualify_rust


class IngressSnapshotV2Rust(unittest.TestCase):
    def test_actual_safe_owner_and_genuine_serde_factory(self):
        selected = os.environ.get("TRNM_INGRESS_SNAPSHOT_V2_RUST_EVIDENCE")
        output = Path(selected) if selected else Path(tempfile.mkdtemp(prefix="trnm-ingress-v2-rust-")) / "run"
        native = os.environ.get("TRNM_INGRESS_SNAPSHOT_V2_NATIVE_EVIDENCE")
        result = qualify_rust.qualify(output, native)
        self.assertEqual(result["status"], "PASS")
        self.assertTrue(result["source_unchanged"])

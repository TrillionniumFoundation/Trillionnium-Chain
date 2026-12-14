"""Original ownership/error suites on the actual statically linked ingress owner."""
from pathlib import Path
import os
import tempfile
import unittest

from hia.platform.worker_journal_ingress_snapshot_static_v1 import qualify


class IngressSnapshotStaticV1(unittest.TestCase):
    def test_actual_static_original_suites_and_complete_final_native_text(self):
        selected = os.environ.get("TRNM_INGRESS_SNAPSHOT_STATIC_V1_EVIDENCE")
        inherited = os.environ.get("HIA_WORKER_SUITE_EVIDENCE")
        if selected:
            output = Path(selected)
        elif inherited:
            output = Path(inherited) / "ingress-snapshot-static-v1"
        else:
            output = Path(tempfile.mkdtemp(prefix="trnm-ingress-static-v1-")) / "run"
        original = os.environ.get("TRNM_INGRESS_SNAPSHOT_V3_ORIGINAL_EVIDENCE")
        result = qualify.qualify(output, original)
        self.assertEqual(result["status"], "PASS")
        self.assertTrue(result["source_unchanged"])
        self.assertEqual(len(result["rust_test_roster"]), 7)
        self.assertEqual(len(result["ownership_compile_refusals"]), 16)
        self.assertEqual(len(result["final_elf_inspection"]), 5)
        self.assertTrue(all(row["all_six_complete_native_texts_compared"]
                            for row in result["final_elf_inspection"].values()))

"""Run the full original delta differential and complete private owner controls."""
import os
from pathlib import Path
import tempfile
import unittest

from hia.platform.state_import_delta.qualify import qualify


class StateImportDeltaOwner(unittest.TestCase):
    def test_complete_original_delta_million_projection_and_kernel_failure(self):
        supplied = os.environ.get("TRNM_HIA_STATE_IMPORT_DELTA_OUTPUT")
        if supplied is None:
            output = Path(tempfile.mkdtemp(prefix="trnm-hia-delta-")) / "qualification"
        else:
            output = Path(supplied)
            self.assertTrue(output.is_absolute(), "Delta evidence output must be absolute")
        # Preserve the complete command streams and every failed control.
        report = qualify(output)
        self.assertEqual(report["status"], "PASS", f"{output}: {report['primary_error']}")
        self.assertEqual(report["source_after"]["status"], "PASS")
        self.assertEqual(report["controls_total"], 11)
        self.assertEqual(len(report["oracle_cases"]), 101)
        self.assertEqual(report["protocol_max_entries"], 1_000_000)
        maximum = next(row for row in report["controls"] if row["name"] ==
                       "actual-protocol-maximum-million-entries-and-million-owned-targets")
        self.assertEqual(maximum["entries"], 1_000_000)
        self.assertEqual(maximum["target_rows"], 1_000_000)
        self.assertTrue(maximum["complete_target_digests"])
        self.assertFalse(report["source_finality_verified"])
        self.assertFalse(report["verified_source_checkpoint_issued"])
        self.assertFalse(report["application_root_recomputed"])
        self.assertFalse(report["original_apply_success_claimed"])
        self.assertTrue(report["data_projection_only"])


if __name__ == "__main__":
    unittest.main()

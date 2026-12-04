"""Run the complete original rowset differential and real private owner controls."""
import os
from pathlib import Path
import tempfile
import unittest

from hia.platform.state_import_rows.qualify import qualify


class StateImportRowsOwner(unittest.TestCase):
    def test_complete_original_rows_private_lifetime_and_kernel_failure(self):
        supplied = os.environ.get("TRNM_HIA_STATE_IMPORT_ROWS_OUTPUT")
        if supplied is None:
            output = Path(tempfile.mkdtemp(prefix="trnm-hia-rowset-")) / "qualification"
        else:
            output = Path(supplied)
            self.assertTrue(output.is_absolute(), "Rowset evidence output must be absolute")
        # Keep every command, source fence and failure in the returned directory.
        # The hosted job uploads this directory even when the qualifier fails.
        report = qualify(output, stream_rows=65_569)
        self.assertEqual(report["status"], "PASS", f"{output}: {report['primary_error']}")
        self.assertEqual(report["source_after"]["status"], "PASS")
        self.assertEqual(report["controls_total"], 11)
        self.assertEqual(len(report["oracle_cases"]), 96)
        self.assertFalse(report["source_finality_verified"])
        self.assertFalse(report["verified_source_checkpoint_issued"])
        self.assertFalse(report["application_root_recomputed"])


if __name__ == "__main__":
    unittest.main()

"""Complete native streamed-row lifecycle with actual Rust and SQLite."""
import os
from pathlib import Path
import tempfile
import unittest

from hia.platform.state_import_row_stream.qualify import qualify


class StateImportRowStreamOwner(unittest.TestCase):
    def test_actual_full_sqlite_value_and_private_stream_lifecycle(self):
        supplied = os.environ.get("TRNM_HIA_STATE_IMPORT_ROW_STREAM_OUTPUT")
        output = Path(supplied) if supplied else Path(tempfile.mkdtemp(prefix="trnm-hia-row-stream-")) / "qualification"
        self.assertTrue(output.is_absolute(), "Evidence output must be absolute")
        report = qualify(output, provider_directory=os.environ.get("TRNM_HIA_STATE_IMPORT_ROW_STREAM_PROVIDER"))
        self.assertEqual(report["status"], "PASS", f"{output}: {report['primary_error']}")
        self.assertEqual(report["source_after"]["status"], "PASS")
        self.assertEqual(report["controls_total"], 10)
        self.assertEqual(report["semantic_status"], "PASS")
        self.assertEqual(report["physical_status"], "PASS")
        self.assertEqual(len(report["oracle_cases"]), 22)
        self.assertEqual(len(report["sqlite_cases"]), 3)
        self.assertFalse(report["single_production_snapshot_owner"])
        self.assertFalse(report["full_100m_capacity_executed"])
        self.assertFalse(report["source_finality_verified"])
        self.assertFalse(report["application_root_recomputed"])


if __name__ == "__main__":
    unittest.main()

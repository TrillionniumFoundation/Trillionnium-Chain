"""Actual original-v2 whole replacement and owned-byte qualification."""
import tempfile
import unittest
from pathlib import Path
from hia.platform.worker_journal_replace_v2.qualify import qualify


class WorkerJournalReplaceV2(unittest.TestCase):
    def test_fresh_complete_original_and_native_cas(self):
        with tempfile.TemporaryDirectory(prefix="trnm-cas-v2-test-") as temporary:
            result = qualify(Path(temporary) / "evidence")
            self.assertEqual(result["status"], "PASS")
            self.assertTrue(result["source_unchanged"])
            self.assertEqual(result["tests_run"], 5)


if __name__ == "__main__":
    unittest.main()

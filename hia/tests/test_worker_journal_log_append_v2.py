"""Actual original Event/Progress transactions and same-read owned diagnostics."""
from pathlib import Path
import os
import tempfile
import unittest

from hia.platform.worker_journal_log_append_v2 import qualify


class WorkerJournalLogAppendV2(unittest.TestCase):
    def test_complete_original_transactions_and_owned_errors(self):
        root = os.environ.get("HIA_WORKER_LOG_V2_EVIDENCE")
        retained = Path(root) if root else Path(tempfile.mkdtemp(prefix="trnm-log-v2-qualification-"))
        retained.mkdir(parents=True, exist_ok=True)
        result = qualify.qualify(retained / "qualification")
        self.assertEqual(result["status"], "PASS")
        self.assertTrue(result["source_unchanged"])
        self.assertEqual(result["capacity_cases"], 17)
        self.assertEqual(result["filesystem_cases"], 35)
        self.assertEqual(result["consumer_executions"], 4)
        self.assertEqual(result["consumer_calls"], 140)


if __name__ == "__main__":
    unittest.main()

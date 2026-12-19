"""Complete original append comparison and same-read failure lifetime gate."""
import os
from pathlib import Path
import tempfile
import unittest

from hia.platform.worker_journal_append_v2 import qualify


class WorkerJournalAppendV2(unittest.TestCase):
    def test_complete_append_and_same_read_diagnostics(self):
        configured = os.environ.get("HIA_WORKER_APPEND_V2_EVIDENCE")
        temporary = None if configured else tempfile.TemporaryDirectory(prefix="trnm-append-v2-")
        directory = Path(configured) if configured else Path(temporary.name)
        try:
            result = qualify.qualify(directory / "qualification")
            self.assertEqual(result["status"], "PASS")
            self.assertTrue(result["source_unchanged"])
            self.assertEqual(result["consumer_executions"], 4)
            self.assertGreater(result["authentic_failed_byte_pairs"], 0)
        finally:
            if temporary:
                temporary.cleanup()


if __name__ == "__main__":
    unittest.main()

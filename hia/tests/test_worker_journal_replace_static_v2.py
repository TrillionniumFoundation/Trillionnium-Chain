"""Complete original CAS and actual ordinary static C/C++ callers."""
import tempfile
import unittest
from pathlib import Path
from hia.platform.worker_journal_replace_static_v2.qualify import qualify


class WorkerJournalReplaceStaticV2(unittest.TestCase):
    def test_fresh_static_cas_owned_failure_lifetimes(self):
        with tempfile.TemporaryDirectory(prefix="trnm-static-cas-v2-test-") as temporary:
            result = qualify(Path(temporary) / "evidence")
            self.assertEqual(result["status"], "PASS")
            self.assertTrue(result["source_unchanged"])
            self.assertEqual(len(result["static_consumers"]), 4)


if __name__ == "__main__":
    unittest.main()

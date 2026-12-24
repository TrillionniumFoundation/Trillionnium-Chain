"""Actual complete Ack lookup v2 original and ownership gate."""
from pathlib import Path
import os
import tempfile
import unittest
from hia.platform.worker_journal_ack_lookup_v2.qualify import qualify


class WorkerJournalAckLookupV2Tests(unittest.TestCase):
    def test_complete_original_and_owned_failure_boundary(self):
        retained = os.environ.get("HIA_WORKER_ACK_LOOKUP_V2_EVIDENCE")
        out = Path(retained) if retained else Path(tempfile.mkdtemp(prefix="trnm-ack-lookup-v2-")) / "qualification"
        proof = qualify(out)
        self.assertEqual(proof["status"], "PASS")
        self.assertEqual(proof["original_case_count"], 35)
        self.assertEqual(proof["consumer_executions"], 4)


if __name__ == "__main__":
    unittest.main()

"""Actual final static consumer gate for complete Ack lookup v2."""
from pathlib import Path
import json
import os
import tempfile
import unittest
from hia.platform.worker_journal_ack_lookup_static_v2.qualify import qualify


class WorkerJournalAckLookupStaticV2Tests(unittest.TestCase):
    def test_actual_static_owners(self):
        retained = os.environ.get("HIA_WORKER_ACK_LOOKUP_STATIC_V2_EVIDENCE")
        peers = os.environ.get("HIA_WORKER_ACK_LOOKUP_STATIC_V2_PEERS")
        out = Path(retained) if retained else Path(tempfile.mkdtemp(prefix="trnm-ack-lookup-static-v2-")) / "qualification"
        result = qualify(out, native_evidence=os.environ.get("HIA_WORKER_ACK_LOOKUP_V2_NATIVE_EVIDENCE"),
                         peers=None if peers is None else json.loads(Path(peers).read_bytes()))
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["consumer_executions"], 4)


if __name__ == "__main__":
    unittest.main()

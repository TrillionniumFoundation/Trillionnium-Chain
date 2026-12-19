"""Actual complete static Ack ownership and optional current-owner composition."""
import json
import os
from pathlib import Path
import tempfile
import unittest

from hia.platform.worker_journal_ack_append_static_v2 import qualify


class WorkerJournalAckAppendStaticV2(unittest.TestCase):
    def test_complete_static_owner(self):
        configured = os.environ.get("HIA_WORKER_ACK_STATIC_V2_EVIDENCE")
        temporary = None if configured else tempfile.TemporaryDirectory(prefix="trnm-ack-static-v2-")
        directory = Path(configured) if configured else Path(temporary.name)
        peer_path = os.environ.get("HIA_WORKER_ACK_STATIC_V2_PEERS")
        peers = None if peer_path is None else json.loads(Path(peer_path).read_bytes())
        try:
            result = qualify.qualify(directory / "qualification", peers=peers,
                native_evidence=os.environ.get("HIA_WORKER_ACK_V2_QUALIFIED_NATIVE"))
            self.assertEqual(result["status"], "PASS")
            self.assertTrue(result["source_unchanged"])
            self.assertEqual(result["consumer_executions"], 4)
        finally:
            if temporary:
                temporary.cleanup()


if __name__ == "__main__":
    unittest.main()

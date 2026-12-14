"""Actual shared Log/Ack final executables and native ownership coexistence."""
from pathlib import Path
import json
import os
import tempfile
import unittest

from hia.platform.worker_journal_log_append_static_v2 import qualify


class WorkerJournalLogAppendStaticV2(unittest.TestCase):
    def test_complete_shared_static_owner(self):
        root = os.environ.get("HIA_WORKER_LOG_STATIC_V2_EVIDENCE")
        retained = Path(root) if root else Path(tempfile.mkdtemp(prefix="trnm-log-static-v2-"))
        retained.mkdir(parents=True, exist_ok=True)
        native = os.environ.get("HIA_WORKER_LOG_V2_QUALIFIED_NATIVE")
        peer_file = os.environ.get("HIA_WORKER_LOG_STATIC_V2_PEERS")
        peers = None if peer_file is None else json.loads(Path(peer_file).read_bytes())
        result = qualify.qualify(retained / "qualification", native_evidence=native, peers=peers)
        self.assertEqual(result["status"], "PASS")
        self.assertTrue(result["source_unchanged"])
        self.assertTrue(result["one_shared_ack_append_file_cache"])
        self.assertTrue(result["no_duplicate_append_image_or_cache"])
        self.assertEqual(result["consumer_executions"], 4)
        self.assertEqual(result["consumer_calls"], 140)
        if peers:
            self.assertTrue(result["seven_owner_coexistence_qualified"])


if __name__ == "__main__":
    unittest.main()

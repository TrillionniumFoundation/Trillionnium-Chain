"""Complete unchanged TaskLock semantics and composable static owner gate."""
from pathlib import Path
import json
import os
import tempfile
import unittest

from hia.platform.worker_task_lock_static_v2 import build
from hia.platform.worker_task_lock_static_v2.qualify import qualify


class WorkerTaskLockStaticV2Tests(unittest.TestCase):
    def test_complete_original_owner_and_final_static_consumers(self):
        selected = os.environ.get("HIA_WORKER_TASK_LOCK_STATIC_V2_EVIDENCE")
        base = Path(selected) if selected else Path(tempfile.mkdtemp(prefix="trnm-task-lock-static-v2-"))
        self.assertTrue(base.is_absolute())
        original = os.environ.get("HIA_WORKER_TASK_LOCK_ORIGINAL_EVIDENCE")
        peers = os.environ.get("HIA_WORKER_TASK_LOCK_PEERS")
        result = qualify(base / "qualification", original_evidence=original,
                         peers=None if peers is None else json.loads(Path(peers).read_bytes()))
        self.assertEqual(result["status"], "PASS")
        self.assertTrue(result["source_unchanged"])
        self.assertTrue(result["peer_source_unchanged"])
        self.assertTrue(result["peer_artifacts_unchanged"])
        self.assertTrue(result["complete_original_tasklock_functions_compared"])
        self.assertTrue(result["original_static_archive_unchanged"])
        self.assertEqual(result["native_objects"], len(build.MEMBERS))
        self.assertEqual(result["defined_globals"], list(build.GLOBALS))
        self.assertEqual(len(result["consumers"]), 4)
        self.assertEqual(result["four_owner_coexistence_qualified"], peers is not None)
        self.assertFalse(result["ordinary_worker_runtime_accepted"])
        self.assertFalse(result["whole_worker_native"])


if __name__ == "__main__":
    unittest.main()

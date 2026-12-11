"""Actual next-task composition; historical independent gates remain open."""
from pathlib import Path
import os
import tempfile
import unittest

from hia.platform.worker_journal_next_task.qualify import qualify


class WorkerJournalNextTaskOrdinaryTests(unittest.TestCase):
    def test_complete_original_native_ordinary_qualification(self):
        selected = os.environ.get("HIA_WORKER_JOURNAL_NEXT_TASK_EVIDENCE")
        base = Path(selected) if selected else Path(tempfile.mkdtemp(prefix="trnm-worker-next-task-"))
        if not base.is_absolute():
            raise ValueError("Next-task evidence directory must be absolute")
        proof = qualify(base / "qualification")
        self.assertEqual(proof["status"], "ORDINARY_OBSERVATIONS_PASS_INDEPENDENT_GATES_OPEN")
        self.assertFalse(proof["complete_independent_qualification"])
        self.assertFalse(proof["c11_cpp17_consumers_executed"])
        self.assertFalse(proof["independent_dynamic_loader_gate_closed"])
        self.assertFalse(proof["whole_worker_native"])
        self.assertFalse(proof["rust_retired"])
        self.assertFalse(proof["production_activation"])


if __name__ == "__main__":
    unittest.main()

"""Actual C11 and C++17 ordinary clients; independent loader and retirement gates stay open."""
from pathlib import Path
import os
import tempfile
import unittest

from hia.platform.worker_journal_next_task.ordinary_consumers import qualify, validate, STATUS


class WorkerJournalNextTaskPublicConsumerTests(unittest.TestCase):
    def test_original_native_public_consumers(self):
        selected = os.environ.get("HIA_WORKER_JOURNAL_NEXT_TASK_CONSUMERS_EVIDENCE")
        base = Path(selected) if selected else Path(tempfile.mkdtemp(prefix="trnm-next-task-public-"))
        if not base.is_absolute():
            raise ValueError("Public consumer evidence directory must be absolute")
        result = qualify(base / "qualification")
        self.assertEqual(result["status"], STATUS)
        self.assertEqual(result["actual_consumers"], 4)
        self.assertEqual(result["actual_calls"], 68)
        self.assertTrue(result["c11_cpp17_consumers_executed"])
        self.assertFalse(result["historical_held_gates_changed"])
        self.assertFalse(result["independent_dynamic_loader_gate_closed"])
        self.assertFalse(result["complete_independent_qualification"])
        self.assertFalse(result["rust_retired"])
        self.assertEqual(validate(base / "qualification"), result)


if __name__ == "__main__":
    unittest.main()

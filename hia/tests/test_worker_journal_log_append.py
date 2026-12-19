"""Complete original/native event and progress append, with full owned files."""
from pathlib import Path
import json
import os
import tempfile
import unittest
from hia.platform.worker_journal_log_append.qualify import qualify


class WorkerJournalLogAppendTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected = os.environ.get("TRNM_JOURNAL_LOG_APPEND_EVIDENCE")
        cls.output = Path(selected).resolve() if selected else Path(tempfile.mkdtemp(prefix="trnm-log-append-")) / "qualification"
        cls.proof = qualify(cls.output)

    def test_complete_original_event_progress_and_persistent_recovery(self):
        self.assertEqual(self.proof["ordinary_requests"], 116)
        self.assertTrue(self.proof["complete_original_functions_executed"])
        self.assertEqual((self.output / "ordinary/original/stdout.raw").read_bytes(),
                         (self.output / "ordinary/native/stdout.raw").read_bytes())

    def test_private_admission_precedes_all_filesystem_effects(self):
        self.assertEqual(self.proof["private_refusal_requests"], 42)
        for role in ("original", "native"):
            self.assertEqual(json.loads((self.output / "refusal" / role / "after.json").read_bytes())["entries"], {})

    def test_complete_filesystem_errors_and_lock_ownership(self):
        self.assertEqual(self.proof["filesystem_pairs"], 35)
        self.assertTrue(all(row["status"] == "PASS" and row["complete_before_after_bytes_compared"]
                            for row in self.proof["filesystem"]))
        rows = {row["name"]: row["replies"][0] for row in self.proof["filesystem"]}
        self.assertEqual(rows["lock-deadline"][1], (3 << 32) | 5)
        self.assertEqual(rows["lock-release-within-deadline"][1], 0)

    def test_real_full_capacity_and_serialize_before_append_order(self):
        self.assertEqual(self.proof["capacity_pairs"], 17)
        rows = {row["name"]: row["replies"][0] for row in self.proof["capacity"]}
        for kind in (1, 2):
            for size in ((64 << 20) - 1, 64 << 20, (64 << 20) + 1):
                row = rows[f"kind-{kind}-encoded-{size}"]
                self.assertEqual(row[4], size)
                self.assertEqual(row[1], 0 if size == (64 << 20) - 1 else (3 << 32) | 8)
        self.assertEqual(rows["oversized-history-json-precedence"][1], (9 << 32) | 9)
        self.assertEqual(rows["oversized-history-count-precedence"][1], (3 << 32) | 10)
        self.assertEqual(rows["history-json-before-append-count"][1], (9 << 32) | 9)
        self.assertEqual(rows["reader-count-before-history-json"][1], (3 << 32) | 10)

    def test_actual_c11_cpp17_clients_at_both_optimization_levels(self):
        self.assertEqual(self.proof["consumer_executions"], 4)
        self.assertEqual(self.proof["consumer_calls"], 28)
        for name in ("c11-O0", "c11-O2", "cpp17-O0", "cpp17-O2"):
            self.assertEqual((self.output / "consumers" / name / "stdout.raw").read_bytes(), b"C_CALLS_PASS 7\n")

    def test_retained_complete_source_and_observations_read_back(self):
        proof = json.loads((self.output / "verification.json").read_bytes())
        self.assertEqual(proof["status"], "PASS")
        self.assertEqual(proof["comparison_groups"], 54)
        self.assertFalse(proof["native_code_executed_by_readback"])
        self.assertTrue(self.proof["complete_file_contents_retained"])
        for field in ("whole_worker_native", "private_submission_implemented",
                      "clock_dependent_ack_implemented", "production_activation"):
            self.assertFalse(self.proof[field])


if __name__ == "__main__":
    unittest.main()

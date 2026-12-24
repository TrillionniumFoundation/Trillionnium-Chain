"""Actual complete Rust/native private manual appends and shared owner lifetime."""
from pathlib import Path
import json
import os
import tempfile
import unittest
from hia.platform.worker_private_manual_append.qualify import qualify


class WorkerPrivateManualAppendTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected = os.environ.get("TRNM_PRIVATE_MANUAL_APPEND_EVIDENCE")
        cls.output = Path(selected).resolve() if selected else Path(tempfile.mkdtemp(prefix="trnm-private-manual-")) / "qualification"
        cls.proof = qualify(cls.output)

    def test_genuine_hia_complete_line_metadata_capacity_and_identity(self):
        self.assertEqual(self.proof["policy_cases"], 33)
        self.assertTrue(self.proof["genuine_hia_domain_decisions"])
        self.assertFalse(self.proof["native"]["emitted_object_literals_are_business_hia"])

    def test_complete_original_admission_and_opaque_unbounded_history(self):
        self.assertEqual(len(self.proof["ordinary"]), 37)
        rows = {row["name"]: row for row in self.proof["ordinary"]}
        for name in ("empty-line", "non-json-line", "nul-in-new-line", "unicode-separators",
                     "opaque-invalid-history", "opaque-non-json-history", "100001-non-json-records",
                     "100001-empty-records"):
            self.assertEqual(rows[name]["status_code"], 0, name)
        self.assertEqual(rows["bare-relative-filename"]["native_stage"], 18)
        self.assertGreater(rows["bare-relative-filename"]["native_result"][6], 0)
        self.assertIsNone(self.proof["record_count_cap"])

    def test_exact_io_error_precedence_partial_writes_and_actual_close_effects(self):
        self.assertEqual(len(self.proof["faults"]), 36)
        rows = {row["name"]: row for row in self.proof["faults"]}
        self.assertEqual(rows["fault-18"]["native_result"][6], 3)
        self.assertEqual(rows["fault-19"]["native_result"][6], len(b"ordinary"))
        self.assertEqual(rows["fault-19"]["native_stage"], 14)
        self.assertEqual(rows["fault-13"]["native_result"][9], (1 << 64) - 5)
        self.assertEqual(rows["fault-14"]["native_result"][10], (1 << 64) - 5)
        self.assertTrue(all(row["complete_error_message_compared"] for row in self.proof["faults"]))

    def test_real_full_64mib_boundaries_and_late_capacity_order(self):
        self.assertEqual(len(self.proof["capacity"]), 9)
        rows = {row["name"]: row for row in self.proof["capacity"]}
        cap = 64 << 20
        for family in ("new-line", "old-history"):
            for size in (cap - 1, cap, cap + 1):
                self.assertEqual(rows[f"{family}-{size}"]["status_code"], 0 if size == cap - 1 else (3 << 32) | 4)
        self.assertEqual(rows["privacy-before-capacity"]["native_stage"], 7)
        self.assertEqual(rows["capacity-before-tail-and-read"]["native_stage"], 8)
        self.assertEqual(rows["crlf-before-create-at-full-size"]["native_stage"], 1)
        self.assertEqual(self.proof["child_timeout_seconds"], 60)

    def test_named_inode_retained_flock_and_one_mutex_across_different_paths(self):
        self.assertEqual(len(self.proof["named_inode"]), 3)
        self.assertTrue(all(row["complete_held_inode_bytes_compared"] for row in self.proof["named_inode"]))
        rows = {row["name"]: row for row in self.proof["named_inode"]}
        self.assertEqual(rows["named-unlink"]["status_code"], (1 << 32) | 2)
        self.assertEqual(rows["named-early-unlink"]["status_code"], (3 << 32) | 2)
        self.assertTrue(self.proof["shared_mutex"]["actual_different_path_mutex_serialization"])
        self.assertTrue(self.proof["shared_mutex"]["actual_inode_flock_wait"])
        self.assertTrue(self.proof["one_shared_owner_context"])

    def test_c11_cpp17_ordinary_context_reuse_after_errors(self):
        self.assertEqual(set(self.proof["consumers"]), {"c11-O0", "c11-O2", "cpp17-O0", "cpp17-O2"})
        for name, row in self.proof["consumers"].items():
            self.assertEqual(row["calls_per_role"], 13)
            self.assertTrue(row["same_singleton_reused_after_errors"])
            self.assertEqual((self.output / "consumers" / name / "native/stdout.raw").read_bytes(),
                             (self.output / "consumers" / name / "original/stdout.raw").read_bytes())

    def test_complete_retained_readback_and_explicit_scope(self):
        proof = json.loads((self.output / "verification.json").read_bytes())
        self.assertEqual(proof["status"], "PASS")
        self.assertEqual(proof["comparison_pairs"], 85)
        self.assertTrue(proof["complete_file_contents_rechecked"])
        self.assertFalse(proof["native_code_executed_by_readback"])
        for field in ("automatic_submission_implemented", "whole_worker_native", "allocator_panic_unwind_equivalence",
                      "runtime_host_business_proxy", "latency_parity_qualified", "production_activation"):
            self.assertFalse(self.proof[field])


if __name__ == "__main__":
    unittest.main()

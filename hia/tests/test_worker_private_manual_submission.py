"""Complete original/native append_submission and shared private owner tests."""
from pathlib import Path
import json
import os
import tempfile
import unittest
from hia.platform.worker_private_manual_submission.qualify import qualify


class WorkerPrivateManualSubmissionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected = os.environ.get("TRNM_PRIVATE_MANUAL_SUBMISSION_EVIDENCE")
        cls.output = Path(selected).resolve() if selected else Path(tempfile.mkdtemp(prefix="trnm-private-manual-submission-")) / "qualification"
        cls.proof = qualify(cls.output)

    def test_genuine_value_kernels_and_one_combined_owner(self):
        native = self.proof["native"]
        self.assertEqual(len(native["inspection"]["genuine_hia_text"]), 10)
        self.assertTrue(native["inspection"]["exactly_one_owner_for_three_submission_APIs"])
        self.assertFalse(native["emitted_object_literals_are_business_hia"])
        self.assertEqual({name: row["cases"] for name, row in self.proof["values"]["kernels"].items()},
                         {"prepare": 176, "record": 180})
        self.assertTrue(self.proof["values"]["actual_native_hia_executed"])

    def test_complete_original_manual_typed_domain_and_full_integer_values(self):
        self.assertEqual(len(self.proof["ordinary"]), 182)
        rows = {row["name"]: row for row in self.proof["ordinary"]}
        for name in ("all-empty", "controls-and-quote", "manual-worker-over-4096", "manual-every-field-over-64k",
                     "task-18446744073709551615", "clock-beyond-u64-ms", "opaque-invalid-history",
                     "100001-opaque-rows", "100001-empty-rows"):
            self.assertEqual(rows[name]["status_code"], 0, name)
            self.assertEqual(rows[name]["clock_calls"], 1, name)
        self.assertGreater(rows["clock-beyond-u64-ms"]["native_result"][14], 0)
        self.assertTrue(self.proof["manual_utf8_values_preserved_without_automatic_domain_validation"])
        self.assertTrue(self.proof["original"]["complete_original_append_submission_compiled"])
        self.assertTrue(self.proof["original"]["one_unchanged_original_mutex"])
        self.assertFalse(self.proof["original"]["original_body_instrumented"])

    def test_private_admission_preserves_all_downstream_results(self):
        self.assertEqual(len(self.proof["private-frames"]), 11)
        for row in self.proof["private-frames"]:
            self.assertEqual(row["status_code"], (4 << 32) | 2)
            self.assertEqual(row["clock_calls"], 0)
            self.assertEqual(row["native_result"][8:], [0] * 24)

    def test_original_error_order_partial_writes_close_results_and_clock(self):
        self.assertEqual(len(self.proof["faults"]), 34)
        rows = {row["name"]: row for row in self.proof["faults"]}
        self.assertEqual(rows["fault-18"]["native_result"][22], 3)
        self.assertEqual(rows["fault-13"]["native_result"][25], (1 << 64) - 5)
        self.assertEqual(rows["fault-14"]["native_result"][26], (1 << 64) - 5)
        self.assertTrue(all(row["clock_calls"] == 1 and row["complete_error_message_compared"]
                            for row in self.proof["faults"]))
        ordinary = {row["name"]: row for row in self.proof["ordinary"]}
        self.assertEqual(ordinary["bare-relative-filename"]["status_code"], (1 << 32) | 2)
        self.assertEqual(ordinary["bare-relative-filename"]["native_result"][28], 1)
        self.assertTrue(self.proof["both_templates_before_clock_before_serialization_before_append"])

    def test_original_64mib_capacity_is_late_after_full_serialization(self):
        self.assertEqual(len(self.proof["capacity"]), 7)
        rows = {row["name"]: row for row in self.proof["capacity"]}
        self.assertEqual(rows["complete-total-0"]["status_code"], 0)
        self.assertEqual(rows["complete-total-1"]["status_code"], (3 << 32) | 4)
        self.assertEqual(rows["oversized-json-creates-file"]["status_code"], (3 << 32) | 4)
        self.assertGreater(rows["oversized-json-creates-file"]["native_result"][6], 64 << 20)
        self.assertEqual(rows["oversized-json-privacy-first"]["status_code"], (3 << 32) | 2)
        self.assertTrue(all(row["clock_calls"] == 1 for row in self.proof["capacity"]))
        self.assertEqual(self.proof["actual_capacity_bytes"], 64 << 20)
        self.assertIsNone(self.proof["record_count_cap"])
        self.assertEqual(self.proof["child_timeout_seconds"], 60)

    def test_actual_shared_mutex_waits_with_raw_automatic_and_typed_calls(self):
        self.assertEqual(set(self.proof["shared_mutex"]),
                         {"typed-raw", "raw-typed", "typed-automatic", "automatic-typed", "typed-typed"})
        self.assertTrue(self.proof["one_context_and_statx_cache_for_three_apis"])
        for row in self.proof["shared_mutex"].values():
            self.assertTrue(row["actual_cross_api_mutex_wait"])
            self.assertTrue(row["actual_retained_inode_flock_wait"])
            self.assertTrue(row["complete_before_blocked_after_bytes_compared"])

    def test_c11_cpp17_reuse_and_recovery_across_three_apis(self):
        self.assertEqual(set(self.proof["consumers"]), {"c11-O0", "c11-O2", "cpp17-O0", "cpp17-O2"})
        for row in self.proof["consumers"].values():
            self.assertEqual(row["calls_per_role"], 24)
            self.assertTrue(row["one_context_reused_across_three_apis"])
            self.assertTrue(row["complete_outputs_compared"])

    def test_retained_complete_readback_explicit_clock_refusal_and_scope(self):
        verified = json.loads((self.output / "verification.json").read_bytes())
        self.assertEqual(verified["status"], "PASS")
        self.assertEqual(verified["comparison_pairs"], 234)
        self.assertTrue(verified["complete_file_contents_rechecked"])
        self.assertFalse(verified["native_code_executed_by_readback"])
        self.assertTrue(self.proof["clock_refusal"]["explicit_clock_error_preserved"])
        self.assertFalse(self.proof["clock_refusal"]["ordinary_original_Result_parity_claimed"])
        for field in ("runtime_host_business_proxy", "clock_fixture_linked_into_runtime_owner", "whole_worker_native",
                      "allocator_panic_unwind_poisoning_equivalence", "latency_parity_qualified", "production_activation"):
            self.assertFalse(self.proof[field])


if __name__ == "__main__":
    unittest.main()

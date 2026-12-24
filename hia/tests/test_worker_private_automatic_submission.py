"""Complete native/Rust automatic transactions and one shared manual owner."""
from pathlib import Path
import json
import os
import tempfile
import unittest
from hia.platform.worker_private_automatic_submission.qualify import qualify


class WorkerPrivateAutomaticSubmissionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected = os.environ.get("TRNM_PRIVATE_AUTOMATIC_SUBMISSION_EVIDENCE")
        cls.output = Path(selected).resolve() if selected else Path(tempfile.mkdtemp(prefix="trnm-private-automatic-")) / "qualification"
        cls.proof = qualify(cls.output)

    def test_actual_genuine_hia_and_one_unchanged_shared_owner_image(self):
        self.assertEqual(self.proof["policy_cases"], 32)
        self.assertTrue(self.proof["genuine_hia_business_decisions"])
        native = self.proof["native"]
        self.assertEqual(len(native["inspection"]["genuine_hia_text"]), 6)
        self.assertTrue(native["inspection"]["exactly_one_manual_owner_image"])
        self.assertFalse(native["emitted_object_literals_are_business_hia"])

    def test_complete_original_arguments_history_and_full_integer_domain(self):
        self.assertEqual(len(self.proof["ordinary"]), 421)
        rows = {row["name"]: row for row in self.proof["ordinary"]}
        for name in ("replay-empty", "replay-retained", "replay-duplicate", "replay-sequence-record",
                     "replay-full-u64-18446744073709551615", "clock-beyond-u64-ms", "new-worker-12"):
            self.assertEqual(rows[name]["status_code"], 0, name)
        self.assertEqual(rows["bare-relative-new"]["status_code"], (1 << 32) | 2)
        self.assertEqual(rows["bare-relative-new"]["native_result"][2], 23)
        self.assertEqual(rows["bare-relative-retained"]["clock_calls"], 0)
        self.assertTrue(self.proof["original"]["complete_original_automatic_function_compiled"])
        self.assertTrue(self.proof["original"]["complete_original_manual_function_compiled"])
        self.assertFalse(self.proof["original"]["original_body_instrumented"])

    def test_actual_io_error_order_partial_writes_and_close_results(self):
        self.assertEqual(len(self.proof["faults"]), 42)
        rows = {row["name"]: row for row in self.proof["faults"]}
        self.assertEqual(rows["fault-18"]["native_result"][7], 3)
        self.assertEqual(rows["fault-19"]["native_result"][2], 19)
        self.assertEqual(rows["fault-13"]["native_result"][10], (1 << 64) - 5)
        self.assertEqual(rows["fault-14"]["native_result"][11], (1 << 64) - 5)
        self.assertEqual(rows["retained-fault-8"]["status_code"], 0)
        self.assertEqual(rows["retained-fault-11"]["clock_calls"], 0)
        self.assertTrue(all(row["complete_error_message_compared"] for row in self.proof["faults"]))

    def test_real_64mib_late_cap_and_initial_metadata_actual_read_distinction(self):
        self.assertEqual(len(self.proof["capacity"]), 13)
        rows = {row["name"]: row for row in self.proof["capacity"]}
        self.assertEqual(rows["retained-history-67108864"]["status_code"], 0)
        self.assertEqual(rows["retained-history-67108865"]["clock_calls"], 0)
        self.assertEqual(rows["new-total-capacity-0"]["status_code"], 0)
        self.assertEqual(rows["new-total-capacity-1"]["status_code"], (3 << 32) | 5)
        self.assertEqual(rows["new-total-capacity-1"]["clock_calls"], 1)
        self.assertEqual(rows["100001-records-new"]["status_code"], 0)
        self.assertEqual(rows["100001-records-late-bad"]["status_code"], (3 << 32) | 9)
        changed = {row["name"]: row for row in self.proof["metadata-mutation"]}
        self.assertEqual(changed["grow-after-initial-metadata"]["native_result"][5:7], [0, 67108865])
        self.assertEqual(changed["shrink-after-initial-metadata"]["native_result"][5:7], [67108863, 0])
        self.assertIsNone(self.proof["record_count_cap"])
        self.assertEqual(self.proof["child_timeout_seconds"], 60)

    def test_retained_and_new_named_inode_checks_after_real_kernel_phases(self):
        self.assertEqual(len(self.proof["named-inode"]), 6)
        rows = {row["name"]: row for row in self.proof["named-inode"]}
        self.assertEqual(rows["retained-replace"]["status_code"], (3 << 32) | 13)
        self.assertEqual(rows["new-replace"]["status_code"], (3 << 32) | 14)
        self.assertEqual(rows["retained-early-unlink"]["status_code"], (3 << 32) | 4)
        self.assertTrue(all(row["complete_held_inode_bytes_compared"] and row["actual_kernel_phase_observed"]
                            and not row["syscall_results_replaced"] for row in rows.values()))

    def test_manual_and_automatic_share_one_mutex_in_both_directions(self):
        self.assertEqual(set(self.proof["shared_mutex"]), {"manual-first", "automatic-first"})
        self.assertTrue(self.proof["one_manual_automatic_context_and_statx_cache"])
        for row in self.proof["shared_mutex"].values():
            self.assertTrue(row["actual_cross_api_mutex_wait"])
            self.assertTrue(row["actual_retained_inode_flock_wait"])
            self.assertTrue(row["complete_before_blocked_after_bytes_compared"])

    def test_c11_cpp17_complete_context_reuse_across_both_apis(self):
        self.assertEqual(set(self.proof["consumers"]), {"c11-O0", "c11-O2", "cpp17-O0", "cpp17-O2"})
        for row in self.proof["consumers"].values():
            self.assertEqual(row["calls_per_role"], 18)
            self.assertTrue(row["one_context_reused_across_both_apis"])
            self.assertTrue(row["complete_outputs_compared"])

    def test_complete_readback_explicit_clock_refusal_and_scope(self):
        verified = json.loads((self.output / "verification.json").read_bytes())
        self.assertEqual(verified["status"], "PASS")
        self.assertTrue(verified["complete_file_contents_rechecked"])
        self.assertFalse(verified["native_code_executed_by_readback"])
        self.assertTrue(self.proof["clock_refusal"]["explicit_clock_error_preserved"])
        self.assertFalse(self.proof["clock_refusal"]["ordinary_original_Result_parity_claimed"])
        for field in ("runtime_host_business_proxy", "clock_fixture_linked_into_runtime_owner", "whole_worker_native",
                      "allocator_panic_unwind_poisoning_equivalence", "latency_parity_qualified", "production_activation"):
            self.assertFalse(self.proof[field])


if __name__ == "__main__":
    unittest.main()

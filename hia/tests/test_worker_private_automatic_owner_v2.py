"""Full automatic v2 filesystem semantics and diagnostic ownership qualification."""
import os
from pathlib import Path
import tempfile
import unittest
from hia.platform.worker_private_automatic_submission_v2.qualify_owner import qualify


class WorkerPrivateAutomaticOwnerV2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected = os.environ.get("HIA_WORKER_AUTOMATIC_OWNER_V2_EVIDENCE")
        cls.output = Path(selected) if selected else Path(tempfile.mkdtemp(prefix="trnm-automatic-owner-v2-")) / "qualification"
        cls.proof = qualify(cls.output)

    def test_full_original_arguments_filesystem_and_actual_faults(self):
        self.assertEqual(len(self.proof["ordinary"]), 421)
        self.assertEqual(len(self.proof["faults"]), 42)
        self.assertEqual(len(self.proof["capacity"]), 13)
        self.assertTrue(self.proof["original"]["complete_original_automatic_function_compiled"])
        self.assertFalse(self.proof["original"]["original_body_instrumented"])
        self.assertTrue(self.proof["complete_outer_error_messages_compared"])

    def test_genuine_business_hia_and_one_shared_owner(self):
        native = self.proof["native"]
        self.assertEqual(len(native["inspection"]["genuine_hia_text"]), 11)
        self.assertTrue(native["inspection"]["exactly_one_context_for_all_submission_APIs"])
        self.assertFalse(native["inspection"]["rwx"])
        self.assertFalse(native["emitted_object_literals_are_business_hia"])
        self.assertTrue(self.proof["same_invocation_owned_diagnostic"])

    def test_full_owned_payloads_and_arbitrary_width_strings(self):
        self.assertEqual(len(self.proof["owned-diagnostics"]), 9)
        rows = {row["name"]: row for row in self.proof["diagnostics"]}
        self.assertGreater(rows["owned-wide-unexpected-1048613"]["bytes"], 1 << 20)
        self.assertTrue(all(row["all_published_bytes_compared"] for row in rows.values()))
        self.assertIn("100001-records-late-bad", rows)
        self.assertFalse(self.proof["owned_diagnostic_reparsed_by_runtime"])

    def test_actual_lifetime_move_idempotence_and_release_error(self):
        self.assertEqual(set(self.proof["lifetime"]), {"c11-O0", "c11-O2", "cpp17-O0", "cpp17-O2"})
        for row in self.proof["lifetime"].values():
            for name in ("path_and_call_independent_lifetime", "move_then_release",
                         "actual_munmap_observed", "double_release",
                         "real_munmap_error_preserves_owner", "same_context_v1_v2_calls", "caller_canaries"):
                self.assertTrue(row[name], name)

    def test_named_inode_controls_shared_mutex_and_ordinary_consumers(self):
        self.assertEqual(len(self.proof["named-inode"]), 6)
        self.assertEqual(len(self.proof["metadata-mutation"]), 2)
        self.assertEqual(set(self.proof["shared_mutex"]), {"manual-first", "automatic-first"})
        self.assertEqual(len(self.proof["consumers"]), 4)
        for row in self.proof["shared_mutex"].values():
            self.assertTrue(row["actual_cross_api_mutex_wait"])
        self.assertTrue(self.proof["clock_refusal"]["explicit_clock_error_preserved"])

    def test_open_production_and_allocator_gates_remain_explicit(self):
        for name in ("serde_typed_error_proved_by_this_owner_qualification",
                     "allocator_panic_unwind_poisoning_equivalence", "whole_worker_native",
                     "production_dispatch_changed", "production_activation", "latency_parity_qualified"):
            self.assertFalse(self.proof[name], name)


if __name__ == "__main__":
    unittest.main()

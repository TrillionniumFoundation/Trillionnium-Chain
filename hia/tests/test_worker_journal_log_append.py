"""Complete original/native event and progress append, with full owned files."""
from pathlib import Path
import json
import os
import tempfile
import unittest
from hia.platform.worker_journal_log_append.qualify import ROOT, identity, qualify, require_execution, verify
from hia.platform.worker_journal_log_append.original import verify_original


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
        self.assertTrue(proof["nested_current_original_verified"])
        self.assertEqual(proof["schema"], "trnm.worker-journal-log-append-readback.v2")
        self.assertTrue(proof["complete_source_owned_roster_verified"])
        self.assertEqual(proof["actual_consumer_executions_verified"], 4)
        self.assertEqual(proof["actual_consumer_calls_verified"], 28)
        required_sources = {
            "hia/platform/worker_journal_append/verification.py",
            "hia/platform/worker_journal_append/original.py",
            "hia/platform/worker_journal_append/build.py",
            "hia/platform/worker_journal_next_task/original.py",
            "hia/platform/worker_journal_next_task/dependency_profile.py",
            "hia/platform/worker_journal_file/original.py",
            "hia/tests/original_locked_graph.py", "hia/tools/ml_dsa_original.py",
            "hia/tools/current_rust_reference.py", "trillionnium/Cargo.lock", "tests/fuzz/Cargo.lock",
        }
        self.assertTrue(required_sources <= self.proof["source_inputs"].keys())
        for mutation in ("missing", "duplicate"):
            incomplete = json.loads(json.dumps(self.proof))
            if mutation == "missing":
                incomplete["comparisons"].pop()
            else:
                incomplete["comparisons"][-1] = incomplete["comparisons"][0]
            with self.subTest(retained_comparison_roster=mutation):
                with self.assertRaisesRegex(ValueError, "source-owned comparison roster"):
                    verify(self.output, override=incomplete)
        for mutation in ("missing", "duplicate"):
            incomplete = json.loads(json.dumps(self.proof))
            if mutation == "missing":
                incomplete["consumers"].pop()
            else:
                incomplete["consumers"][-1] = incomplete["consumers"][0]
            with self.subTest(retained_consumer_roster=mutation):
                with self.assertRaisesRegex(ValueError, "consumer roster"):
                    verify(self.output, override=incomplete)
        for field in ("whole_worker_native", "private_submission_implemented",
                      "clock_dependent_ack_implemented", "production_activation"):
            promoted = json.loads(json.dumps(self.proof))
            promoted[field] = True
            with self.subTest(retained_scope=field):
                with self.assertRaisesRegex(ValueError, "qualification scope"):
                    verify(self.output, override=promoted)
        for role, binary in (("original", self.output / "original/log-append-reference"),
                             ("native", self.output / "normal-native")):
            directory = self.output / "ordinary" / role
            row = json.loads((directory / "observation.json").read_bytes())
            expected = {"argv": [binary], "cwd": directory / "fs", "artifact": identity(binary)}
            require_execution(row, **expected)
            for field, value in (("argv", []), ("cwd", str(self.output)), ("artifact_after", {}),
                                 ("exit_code", False), ("timeout_seconds", 61), ("seconds", 60)):
                altered = json.loads(json.dumps(row))
                altered[field] = value
                with self.subTest(retained_pair=role, changed=field):
                    with self.assertRaisesRegex(ValueError, "execution identity/command/budget"):
                        require_execution(altered, **expected)
        for name in ("c11-O0", "c11-O2", "cpp17-O0", "cpp17-O2"):
            directory = self.output / "consumers" / name
            binary = directory / "caller"
            row = json.loads((directory / "execution.json").read_bytes())
            expected = {"argv": [binary, directory / "fs"], "cwd": ROOT,
                        "artifact": identity(binary), "library": identity(self.output / "native/owner.so")}
            require_execution(row, **expected)
            altered = json.loads(json.dumps(row))
            altered["library_before"] = {}
            with self.subTest(retained_consumer_library=name):
                with self.assertRaisesRegex(ValueError, "consumer library"):
                    require_execution(altered, **expected)
        legacy = json.loads(json.dumps(self.proof))
        legacy["schema"] = "trnm.worker-journal-log-append-qualification.v1"
        with self.assertRaisesRegex(ValueError, "namespace"):
            verify(self.output, override=legacy)
        original = json.loads((self.output / "original/original-build.json").read_bytes())
        legacy_original = json.loads(json.dumps(original))
        legacy_original["schema"] = "trnm.original-worker-log-append.v1"
        with self.assertRaisesRegex(ValueError, "namespace"):
            verify_original(self.output / "original", override=legacy_original)
        stale_nested = json.loads(json.dumps(original))
        stale_nested["append_original"]["schema"] = "trnm.original-worker-journal-append.v1"
        with self.assertRaisesRegex(ValueError, "nested original receipt"):
            verify_original(self.output / "original", override=stale_nested)
        boolean_exit = json.loads(json.dumps(original))
        boolean_exit["compiler_command"]["exit_code"] = False
        with self.assertRaisesRegex(ValueError, "compiler command"):
            verify_original(self.output / "original", override=boolean_exit)
        self.assertTrue(self.proof["complete_file_contents_retained"])
        for field in ("whole_worker_native", "private_submission_implemented",
                      "clock_dependent_ack_implemented", "production_activation"):
            self.assertFalse(self.proof[field])


if __name__ == "__main__":
    unittest.main()

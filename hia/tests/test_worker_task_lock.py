"""Complete task-sidecar path, nonblocking ownership and explicit Drop unlock."""
from pathlib import Path
import json
import os
import tempfile
import unittest
from hia.platform.worker_task_lock import contract
from hia.platform.worker_task_lock.cases import CASES, FALLBACK, MAX, path_corpus
from hia.platform.worker_task_lock.original import DECLARATIONS, JOURNAL_DECLARATIONS
from hia.platform.worker_task_lock.qualify import MUTATIONS, qualify, validate


class WorkerTaskLockTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected = os.environ.get("HIA_WORKER_TASK_LOCK_EVIDENCE")
        base = Path(selected) if selected else Path(tempfile.mkdtemp(prefix="trnm-worker-task-lock-"))
        if not base.is_absolute():
            raise ValueError("HIA_WORKER_TASK_LOCK_EVIDENCE must name an absolute fresh evidence base")
        cls.output = base / "qualification"
        cls.proof = qualify(cls.output)

    def test_complete_original_task_struct_drop_and_helpers_are_unchanged(self):
        original = self.proof["original"]
        self.assertEqual(original["complete_source_sha256"], contract.ORIGINAL_SHA256)
        self.assertEqual(set(original["unchanged_declarations"]),
                         set(DECLARATIONS) | {"worker_journal::" + name for name in JOURNAL_DECLARATIONS})
        self.assertTrue(original["complete_original_functions_compiled"])
        self.assertTrue(original["original_drop_unchanged"])
        self.assertFalse(original["original_body_instrumented"])

    def test_genuine_hia_keeps_raw_parent_fallback_and_full_u64_decimal(self):
        proof = json.loads((self.output / "path-values/result.json").read_text())
        self.assertEqual(len(proof["cases"]), len(path_corpus()))
        values = {(bytes.fromhex(row["path_hex"]), row["task"]): bytes.fromhex(row["original_hex"])
                  for row in proof["cases"]}
        suffix = b".task-18446744073709551615.lock"
        self.assertEqual(values[(b"raw-\xff/acks", MAX)], b"raw-\xff/.acks" + suffix)
        self.assertEqual(values[(b"folder/\xff", MAX)], b"folder/." + FALLBACK + suffix)
        self.assertEqual(values[(b"folder/\xff\0", MAX)], b"folder/." + FALLBACK + suffix)
        self.assertEqual(values[(b"", MAX)], b"./." + FALLBACK + suffix)
        self.assertEqual(values[(b".", MAX)], b"." + FALLBACK + suffix)
        self.assertEqual(values[(b"a", 0)], b".a.task-0.lock")
        self.assertTrue(all(set(row["native"]) == {"direct", "selfhost"} for row in proof["cases"]))
        self.assertFalse(proof["host_path_business_proxy"])

    def test_live_nonblocking_owner_explicit_unlock_with_retained_dup(self):
        for row in self.proof["cases"]:
            if row["native"]["case"]["expected"]:
                continue
            for role in ("original", "native"):
                observed = row[role]
                self.assertTrue(observed["lifetime"]["retained_dup_explicit_unlock"])
                self.assertTrue(observed["lifetime"]["reacquired_with_dup_live"])
                self.assertTrue(observed["lifetime"]["stable_inode"])
                self.assertEqual(observed["operations"][1]["acquired"], 0)
                for operation in observed["operations"]:
                    if operation["action"] == "release":
                        self.assertTrue(operation["actual_fd_closed"])
                        if role == "native":
                            self.assertEqual(operation["native_owner_maps_after"], [])

    def test_original_filesystem_errors_side_effects_and_existing_bytes(self):
        self.assertEqual([row["name"] for row in self.proof["cases"]], [row["name"] for row in CASES])
        rows = {row["name"]: row["native"] for row in self.proof["cases"]}
        self.assertEqual([(bytes.fromhex(row["path_hex"]), row["kind"]) for row in rows["nul-leaf"]["after"]],
                         [(b"new", "directory")])
        self.assertEqual(rows["existing"]["before"], rows["existing"]["after"])
        for name in ("raw-leaf-fallback", "invalid-utf8-with-nul-fallback", "ack-directory", "ack-symlink"):
            self.assertEqual(rows[name]["operations"][0]["status"], 0)
        self.assertTrue(all(row["same_original_result"] for row in self.proof["cases"]))

    def test_reusable_c11_cpp17_consumers_and_exact_native_boundary(self):
        self.assertEqual([(row["language"], row["optimization"]) for row in self.proof["consumers"]],
                         [(language, optimization) for language in ("c11", "c++17") for optimization in ("-O0", "-O2")])
        for row in self.proof["consumers"]:
            self.assertTrue(row["native"]["retained_bytes"])
            self.assertTrue(row["native"]["retained_dup_explicit_unlock"])
            self.assertEqual(row["native"]["repeated_owners"], 32)
        inspection = self.proof["native"]["inspection"]
        self.assertEqual(inspection["public_exports"], list(contract.PUBLIC))
        self.assertEqual(inspection["runtime_imports"], [])
        self.assertEqual(inspection["lock_sha256"], contract.LOCK_SHA256)
        self.assertFalse(inspection["rwx"])
        self.assertTrue(inspection["one_embedded_file_statx_cache"])
        self.assertFalse(self.proof["whole_worker_native"])

    def test_independent_readback_rejects_missing_or_correlated_evidence(self):
        self.assertEqual(validate(self.output)["status"], "PASS")
        controls = json.loads((self.output / "readback-controls.json").read_text())
        self.assertEqual(controls["refused"], list(MUTATIONS))
        self.assertTrue(controls["baseline_unchanged"])


if __name__ == "__main__":
    unittest.main()

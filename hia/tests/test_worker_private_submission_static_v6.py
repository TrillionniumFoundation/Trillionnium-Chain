"""Require full unchanged-function qualification of the nineteen-object owner."""
import ast
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile
import unittest

from hia.platform.worker_private_submission_static_v6 import derive
from hia.platform.worker_private_submission_static_v6.qualify import qualify, validate_needed


class StaticQualificationDerivationTests(unittest.TestCase):
    def test_exact_derivation_preserves_original_observation_and_matrix(self):
        proof = derive.verify()
        self.assertEqual(proof["original"]["sha256"], derive.FROZEN_SHA256)
        self.assertEqual(proof["qualification_schema"],
                         "trnm.worker-private-submission-static-qualification.v6")
        before = derive.FROZEN.read_text()
        after = derive.qualifier().decode()
        original = {node.name: node for node in ast.parse(before).body if isinstance(node, ast.FunctionDef)}
        static = {node.name: node for node in ast.parse(after).body if isinstance(node, ast.FunctionDef)}
        for name in ("require", "identity", "save", "sources", "command", "snapshot", "projection",
                     "history", "manual_history", "compare_pair", "caller_controls"):
            self.assertEqual(ast.dump(original[name]), ast.dump(static[name]), name)
        intervals = (
            ('        base = {"seconds": 1_700_000_000,', '        artifacts = {'),
            ('        cases = ("new", "new-alt",', '        ownership = caller_controls('),
        )
        for start, end in intervals:
            self.assertEqual(before[before.index(start):before.index(end)],
                             after[after.index(start):after.index(end)])
        poison_start = '    observations = {}\n    for role in ("original", "native"):'
        poison_end = '    save(output / "poison-allocation-observation.json", result)'
        unchanged = before[before.index(poison_start):before.index(poison_end)]
        self.assertIn(unchanged, after)
        self.assertNotIn('"dylib=trnm_worker_private_manual_continuation_v4"', after)

    def test_changed_frozen_source_and_nonunique_anchor_are_rejected(self):
        raw = derive.FROZEN.read_bytes()
        for changed in (raw + b"\n", raw.replace(b"clock_replayed", b"clock_simulated", 1)):
            with self.assertRaisesRegex(ValueError, "Frozen facade qualification changed"):
                derive.qualifier(changed)
        for source in ("absent", "anchor anchor"):
            with self.assertRaisesRegex(ValueError, "anchor is not unique"):
                derive.once(source, "anchor", "replacement")

    def test_runtime_dependencies_reject_private_dso_and_unbound_fixture(self):
        exact = ["libtrnm_continuation_fixture.so", "libgcc_s.so.1", "libc.so.6", "ld-linux-x86-64.so.2"]
        self.assertEqual(validate_needed(exact), tuple(exact))
        invalid = (exact + ["libtrnm_worker_private_manual_continuation_v4.so"],
                   exact + ["libextra.so"], exact + ["libc.so.6"], exact[1:],
                   ["libtrnm_continuation_fixture.so", "libc.so.6"])
        for needed in invalid:
            with self.subTest(needed=needed):
                with self.assertRaisesRegex(ValueError, "undeclared dependency"):
                    validate_needed(needed)


class WorkerPrivateSubmissionStaticV6Tests(unittest.TestCase):
    def test_complete_static_entries_and_actual_owned_error_guard(self):
        configured = os.environ.get("HIA_WORKER_PRIVATE_SUBMISSION_STATIC_V6_EVIDENCE")
        parent = (Path(configured).resolve() if configured else
                  Path(tempfile.mkdtemp(prefix="trnm-private-submission-static-v6-")))
        parent.mkdir(parents=True, exist_ok=True)
        source = Path(__file__).resolve()
        before = sha256(source.read_bytes()).hexdigest()
        evidence = parent / "qualification"
        try:
            result = qualify(evidence)
        finally:
            after = sha256(source.read_bytes()).hexdigest()
            (parent / "unittest-entry.json").write_text(json.dumps({
                "module": str(source), "source_before": before, "source_after": after,
                "evidence": str(evidence), "retained_on_success_and_failure": True,
                "production_activation": False,
            }, sort_keys=True, indent=2) + "\n")
        self.assertEqual(before, after)
        self.assertEqual(result["status"], "PASS")
        self.assertTrue(result["source_unchanged"])
        self.assertEqual(result["schema"], "trnm.worker-private-submission-static-qualification.v6")
        self.assertEqual(result["paired_histories"], 68)
        self.assertEqual(result["fresh_processes"], 136)
        self.assertEqual(result["complete_original_function_pairs"], 77)
        self.assertEqual(result["static_native_objects"], 19)
        self.assertEqual(result["public_entries"], 23)
        self.assertEqual(result["genuine_hia_bodies"], 11)
        self.assertEqual(len(result["caller_compile_fail_controls"]), 3)
        self.assertTrue(result["all_three_new_operations_share_actual_custodian"])
        allocator = result["actual_poison_guard_factory_observation"]
        self.assertTrue(allocator["raw_typed_genuine_error_allocation_guard_equal"])
        self.assertTrue(allocator["selected_automatic_error_allocation_guard_equal"])
        for inspection in (result["native_inspection"], allocator["static_inspection"]):
            self.assertFalse(inspection["native_private_dso_loaded"])
            self.assertEqual(inspection["archive_members"], 19)
            self.assertEqual(len(inspection["public"]), 23)
            self.assertEqual(len(inspection["genuine_hia_text"]), 11)
            self.assertTrue(inspection["host_dependencies_independently_restricted"])
            self.assertTrue(all(row["all_instruction_bytes_compared"]
                                for row in inspection["genuine_hia_text"].values()))
        self.assertFalse(result["native_private_shared_object_linked"])
        self.assertFalse(result["whole_worker_native"])
        self.assertFalse(result["production_activation"])


if __name__ == "__main__":
    unittest.main()

"""Actual next-task composition; historical independent gates remain open."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import tempfile
import unittest

from hia.platform.worker_journal_next_task import state_parser
from hia.platform.worker_journal_next_task.qualify import qualify, sources
from hia.platform.worker_journal_next_task.qualification.genuine_parser_boundaries import compare


class WorkerJournalNextTaskOrdinaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected = os.environ.get("HIA_WORKER_JOURNAL_NEXT_TASK_EVIDENCE")
        cls.base = Path(selected) if selected else Path(tempfile.mkdtemp(prefix="trnm-worker-next-task-"))
        if not cls.base.is_absolute():
            raise ValueError("Next-task evidence directory must be absolute")
        cls.source_before = sources()
        cls.proof = qualify(cls.base / "qualification")

    @classmethod
    def tearDownClass(cls):
        if sources() != cls.source_before:
            raise AssertionError("Next-task production/test source changed during actual qualification")

    def test_complete_original_native_ordinary_qualification(self):
        proof = self.proof
        self.assertEqual(proof["status"], "ORDINARY_OBSERVATIONS_PASS_INDEPENDENT_GATES_OPEN")
        self.assertFalse(proof["complete_independent_qualification"])
        self.assertFalse(proof["c11_cpp17_consumers_executed"])
        self.assertFalse(proof["independent_dynamic_loader_gate_closed"])
        self.assertFalse(proof["whole_worker_native"])
        self.assertFalse(proof["rust_retired"])
        self.assertFalse(proof["production_activation"])
        self.assertTrue(json.loads((self.base / "qualification/native/build.json").read_bytes())
                        ["genuine_hia_state_parser"])

    def test_genuine_parser_preserves_original_span_and_ignoredany_behavior(self):
        proof = compare(self.base / "qualification/original/journal-reference.so",
                        self.base / "qualification/native/owner.so",
                        self.base / "genuine-parser-boundaries")
        self.assertEqual((proof["status"], proof["cases"], proof["over_one_mib_calls"]), ("PASS", 6, 4))
        self.assertFalse(proof["independent_dynamic_loader_gate_closed"])

    def test_genuine_parser_readback_refuses_unbound_sources_and_receipts(self):
        baseline = self.base / "qualification/native/state-parser"
        controls = self.base / "genuine-parser-evidence-controls"
        controls.mkdir()
        def hashes():
            return {p.relative_to(baseline).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in baseline.rglob("*") if p.is_file()}
        before = hashes()
        self.assertEqual(state_parser.verify(baseline)["sha256"], state_parser.OBJECT_SHA256)
        rows = []
        for label in ("source", "composed", "core", "wire", "compiler-receipt",
                      "fallback-claim", "context-capacity", "include-roster"):
            target = controls / label
            shutil.copytree(baseline, target)
            if label in ("source", "composed", "wire"):
                name = {"source": "source/" + state_parser.SOURCE,
                        "composed": "composed.hepta", "wire": "source.wire"}[label]
                path = target / name
                path.write_bytes(path.read_bytes() + b"\n")
            elif label == "core":
                path = target / "core.json"
                value = json.loads(path.read_bytes())
                value["module"] = "unbound_changed_core"
                state_parser.save(path, value)
            elif label == "compiler-receipt":
                path = target / "producer/compiler.receipt.json"
                value = json.loads(path.read_bytes())
                value["stdin_sha256"] = "0" * 64
                state_parser.save(path, value)
            elif label == "fallback-claim":
                path = target / "receipt.json"
                value = json.loads(path.read_bytes())
                value["claims"]["fallback_used"] = True
                state_parser.save(path, value)
            elif label == "context-capacity":
                path = target / "build.json"
                value = json.loads(path.read_bytes())
                value["private_context_bytes"] += 8
                state_parser.save(path, value)
            else:
                path = target / "source/components.json"
                value = json.loads(path.read_bytes())
                value["includes"][state_parser.SOURCE] = []
                state_parser.save(path, value)
            try:
                state_parser.verify(target)
            except (ValueError, KeyError) as error:
                rows.append({"name": label, "refused": True, "reason": str(error)})
            else:
                self.fail("Unbound genuine-parser evidence was accepted: " + label)
        self.assertEqual(hashes(), before)
        state_parser.save(controls / "report.json", {
            "schema": "trnm.worker-state-hia-evidence-controls.v1", "status": "PASS",
            "cases": len(rows), "rows": rows, "baseline_unchanged": True,
            "baseline_files": before, "mutated_executable_run": False})
        self.assertEqual(len(rows), 8)


if __name__ == "__main__":
    unittest.main()

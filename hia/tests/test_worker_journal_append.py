"""Fresh exact-original/native append transactions and ordinary public callers."""
from pathlib import Path
import json
import os
import tempfile
import unittest
from hia.platform.worker_journal_append import contract
from hia.platform.worker_journal_append.qualify import qualify
from hia.platform.worker_journal_append.verification import summary_shape, original_build
from hia.platform.elf_object_storage import verify_retained

class WorkerJournalAppendTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected = os.environ.get("TRNM_JOURNAL_APPEND_EVIDENCE")
        cls.output = (Path(selected).resolve() if selected else
                      Path(tempfile.mkdtemp(prefix="trnm-worker-journal-append-")) / "qualification")
        cls.proof = qualify(cls.output)

    def test_complete_append_original_native_transactions(self):
        proof = self.proof
        self.assertEqual(proof["transaction_pairs"], 60)
        self.assertTrue(all(row["status"] == "PASS" for row in proof["transactions"]))
        rows = {row["name"]: row["reply"] for row in proof["transactions"]}
        self.assertEqual(rows["oversized-valid-creates-file"][1], (3 << 32) | 8)
        self.assertEqual(rows["oversized-valid-history-error"][1], (9 << 32) | 9)
        self.assertEqual(rows["oversized-valid-record-limit"][1], (3 << 32) | 10)
        self.assertEqual(rows["oversized-line-break-before-mkdir"][1], (3 << 32) | 11)
        self.assertEqual(rows["history-json-before-append-count"][1], (9 << 32) | 9)
        self.assertEqual(rows["reader-count-before-history-json"][1], (3 << 32) | 10)
        self.assertEqual(rows["duplicate-value-overflow-new"][7], 1)
        self.assertEqual(rows["duplicate-value-overflow-history"][7], 2)
        self.assertEqual(rows["lock-deadline"][1], (3 << 32) | 5)
        self.assertEqual(rows["lock-release-within-deadline"][1], 0)

    def test_ordinary_protocol_and_persistent_process(self):
        self.assertEqual(self.proof["ordinary_protocol_pairs"], 38)
        self.assertEqual(self.proof["persistent_stream_pairs"], 1)
        self.assertEqual(self.proof["persistent_stream_requests"], 6)
        original = (self.output / "stream/original/stdout.raw").read_bytes()
        native = (self.output / "stream/native/stdout.raw").read_bytes()
        self.assertEqual(original, native)
        self.assertEqual(len(native), 6*contract.RESPONSE.size)

    def test_actual_c11_cpp17_public_calls(self):
        self.assertEqual(self.proof["consumer_executions"], 4)
        self.assertEqual(self.proof["consumer_calls"], 20)
        for name in ("c11-O0", "c11-O2", "cpp17-O0", "cpp17-O2"):
            self.assertEqual((self.output / "consumers" / name / "stdout.raw").read_bytes(),
                             b"C_CALLS_PASS 5\n")

    def test_reference_storage_preserves_original_emitted_object(self):
        native = self.output / "native"
        owner = (native / "owner.o").read_bytes()
        self.assertEqual(len(owner), 62632)
        self.assertEqual(contract.digest(owner),
                         "b6d60c3d6e13d9e2a65a5a5d28a7bd44369b08fad0e44e8481544996568ed540")
        reference = native / "reference"
        self.assertEqual((reference / "reference.o").read_bytes(),
                         (reference / "object-storage/assembled.o").read_bytes())
        self.assertEqual(verify_retained(reference / "object-storage"), owner)

    def test_retained_source_and_actual_observation_readback(self):
        checked = json.loads((self.output / "verification.json").read_text())
        self.assertEqual(checked["status"], "PASS")
        self.assertEqual(checked["source_inputs"], len(self.proof["source_inputs"]))
        self.assertFalse(checked["native_code_executed_by_readback"])
        self.assertFalse(checked["historical_loader_hold_resolved"])
        summary_shape(self.proof)
        for name, invalid in (("schema", "trnm.worker-journal-append-qualification.v1"),
                              ("dependency_profile", {})):
            with self.subTest(current_reference_field=name), self.assertRaises(ValueError):
                summary_shape(dict(self.proof, **{name: invalid}))
        original = json.loads((self.output / "original/original-build.json").read_bytes())
        for name, invalid in (("schema", None), ("dependency_profile", {}),
                              ("manifest", {"bytes": 0, "sha256": "0" * 64})):
            with self.subTest(original_reference_field=name), self.assertRaises(ValueError):
                original_build(self.output / "original", self.output / "source",
                               override=dict(original, **{name: invalid}))
        boolean_exit = json.loads(json.dumps(original))
        boolean_exit["compiler_command"]["exit_code"] = False
        with self.assertRaises(ValueError):
            original_build(self.output / "original", self.output / "source", override=boolean_exit)
        for name, invalid in (("transaction_pairs", 59), ("ordinary_protocol_pairs", 37),
                              ("consumer_calls", 19), ("historical_loader_hold_resolved", True),
                              ("whole_worker_native", True), ("production_activation", True)):
            bad = dict(self.proof, **{name: invalid})
            with self.subTest(field=name), self.assertRaises(ValueError):
                summary_shape(bad)

if __name__ == "__main__":
    unittest.main()

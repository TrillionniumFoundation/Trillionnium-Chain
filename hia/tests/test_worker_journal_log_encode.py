"""Complete original serializers for WorkerEvent, ProgressRecord and SubmissionRecord."""
import os
from pathlib import Path
import tempfile
import unittest
from hia.platform.worker_journal_log_encode import qualify


class WorkerJournalLogEncode(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected=os.environ.get("HIA_WORKER_JOURNAL_LOG_ENCODE_EVIDENCE")
        if selected:
            cls.directory=Path(selected).absolute()/"qualification"
            cls.directory.parent.mkdir(parents=True,exist_ok=True)
        else:
            cls.temporary=tempfile.TemporaryDirectory(prefix="trnm-worker-log-encode-")
            cls.addClassCleanup(cls.temporary.cleanup)
            cls.directory=Path(cls.temporary.name)/"qualification"
        cls.proof,cls.readback=qualify.qualify(cls.directory)

    def test_all_original_derived_types_match_actual_direct_and_selfhost(self):
        proof=self.proof
        self.assertTrue(proof["original_graph_freshly_built"])
        self.assertTrue(proof["original_types_inserted_unchanged"])
        self.assertEqual(set(proof["serialization_type_pins"]),
                         {"WorkerEvent","ProgressRecord","SubmissionRecord"})
        self.assertEqual(proof["corpus"]["cases"],5906)
        self.assertEqual(proof["comparisons"]["selfhost"]["cases"],5906)
        self.assertEqual(proof["comparisons"]["direct"]["cases"],5890)
        self.assertEqual(proof["corpus"]["record_kinds"],{"1":1778,"2":1590,"3":2538})
        for backend in ("direct","selfhost"):
            self.assertEqual(proof["comparisons"][backend]["differences"],0)

    def test_full_u128_u64_signed_i32_and_optional_nonce(self):
        groups=self.proof["corpus"]["groups"]
        self.assertEqual(groups["integers"],2805)
        self.assertEqual(groups["signed"],100)
        self.assertEqual(groups["nonce"],24)
        self.assertFalse(self.proof["runtime_host_business_proxy"])

    def test_all_string_fields_and_physical_arena_orders(self):
        self.assertEqual(self.proof["corpus"]["groups"],
            {"integers":2805,"signed":100,"nonce":24,"strings":728,"arena-order":763,
             "varied":384,"private-refusal":1044,"capacity":42,"wide":13,"full-domain":3})

    def test_short_live_buffers_and_private_refusal_precedence(self):
        self.assertEqual(self.proof["ordinary_private_capacity_cases"],42)
        self.assertEqual(self.proof["comparisons"]["selfhost"]["statuses"],
                         {"0":4832,"100":15,"101":12,"102":1047})
        self.assertFalse(self.proof["historical_held_gates_changed"])
        self.assertFalse(self.proof["independent_dynamic_loader_gate_closed"])

    def test_full_outputs_preserve_serialization_before_append_order(self):
        full=self.proof["comparisons"]["selfhost"]["full_domain"]
        self.assertEqual([(row["record_kind"],row["json_bytes"]) for row in full],
                         [(1,(64<<20)-1),(2,64<<20),(3,(64<<20)+1)])
        self.assertIsNone(self.proof["selfhost_semantic_input_limit"])
        self.assertIsNone(self.proof["selfhost_semantic_output_limit"])
        self.assertFalse(self.proof["newline_emitted"])
        self.assertFalse(self.proof["clock_acquisition_replaced"])
        self.assertFalse(self.proof["template_construction_replaced"])
        self.assertFalse(self.proof["append_io_replaced"])

    def test_complete_provenance_and_independent_readback(self):
        self.assertEqual(len(self.proof["offline_controls"]),9)
        self.assertTrue(all(row["refused"] and not row["modified_executable_executed"]
                            for row in self.proof["offline_controls"]))
        self.assertEqual(self.readback["status"],"INDEPENDENT_COMPLETE_READBACK_PASS")
        self.assertFalse(self.proof["whole_worker_native"])
        self.assertFalse(self.proof["rust_retired"])


if __name__=="__main__":
    unittest.main()

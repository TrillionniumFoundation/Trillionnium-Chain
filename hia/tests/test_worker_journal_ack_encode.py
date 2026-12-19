"""Original AckRecord serialization vs actual Direct and Selfhost products."""
import os
from pathlib import Path
import tempfile
import unittest

from hia.platform.worker_journal_ack_encode import qualify


class WorkerJournalAckEncode(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected=os.environ.get("HIA_WORKER_JOURNAL_ACK_ENCODE_EVIDENCE")
        if selected:
            cls.directory=Path(selected).absolute()/"qualification"
            cls.directory.parent.mkdir(parents=True,exist_ok=True)
        else:
            cls.temporary=tempfile.TemporaryDirectory(prefix="trnm-ack-encode-")
            cls.addClassCleanup(cls.temporary.cleanup)
            cls.directory=Path(cls.temporary.name)/"qualification"
        cls.proof,cls.readback=qualify.qualify(cls.directory)

    def test_original_serialization_matches_actual_direct_and_selfhost(self):
        proof=self.proof
        self.assertTrue(proof["original_graph_freshly_built"])
        self.assertTrue(proof["original_type_inserted_unchanged"])
        self.assertEqual(proof["serialization_operation"],"serde_json::to_string(&rec)")
        self.assertEqual(proof["corpus"]["cases"],2050)
        self.assertEqual(proof["comparisons"]["selfhost"]["cases"],2050)
        self.assertEqual(proof["comparisons"]["direct"]["cases"],2044)
        for backend in ("direct","selfhost","pipeline"):
            self.assertEqual(proof["comparisons"][backend]["differences"],0)

    def test_full_width_integers_strings_options_and_arena_orders(self):
        self.assertEqual(self.proof["corpus"]["groups"],
            {"integers":935,"strings":280,"options":81,"arena-order":121,
             "varied":256,"private-refusal":357,"capacity":14,"wide":3,"full-domain":3})
        self.assertEqual(self.proof["comparisons"]["selfhost"]["statuses"],
                         {"0":1684,"100":5,"101":4,"102":357})
        self.assertFalse(self.proof["runtime_host_business_proxy"])

    def test_actual_native_decoder_to_serializer_composition(self):
        self.assertEqual(self.proof["corpus"]["decoder_pipeline_cases"],137)
        self.assertEqual(self.proof["comparisons"]["pipeline"]["cases"],137)
        self.assertEqual(self.proof["comparisons"]["pipeline"]["statuses"],{"0":137})
        self.assertEqual(self.readback["actual_decoder_pipeline_cases"],137)

    def test_live_capacity_refusals_and_full_output_domain(self):
        self.assertEqual(self.proof["ordinary_private_capacity_cases"],14)
        self.assertEqual([row["json_bytes"] for row in
                          self.proof["comparisons"]["selfhost"]["full_domain"]],
                         [(64<<20)-1,64<<20,(64<<20)+1])
        self.assertIsNone(self.proof["selfhost_semantic_input_limit"])
        self.assertIsNone(self.proof["selfhost_semantic_output_limit"])
        self.assertFalse(self.proof["newline_emitted"])
        self.assertFalse(self.proof["clock_acquisition_replaced"])
        self.assertFalse(self.proof["append_io_replaced"])

    def test_complete_provenance_and_independent_readback(self):
        self.assertEqual(len(self.proof["offline_controls"]),9)
        self.assertTrue(all(row["refused"] and not row["modified_executable_executed"]
                            for row in self.proof["offline_controls"]))
        self.assertEqual(self.readback["status"],"INDEPENDENT_COMPLETE_READBACK_PASS")
        self.assertFalse(self.proof["historical_held_gates_changed"])
        self.assertFalse(self.proof["independent_dynamic_loader_gate_closed"])
        self.assertFalse(self.proof["whole_worker_native"])
        self.assertFalse(self.proof["rust_retired"])


if __name__=="__main__":
    unittest.main()

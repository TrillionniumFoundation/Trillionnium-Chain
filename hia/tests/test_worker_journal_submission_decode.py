"""Complete actual SubmissionRecord from_str and native serializer composition."""
import os
from pathlib import Path
import tempfile
import unittest

from hia.platform.worker_journal_submission_decode import qualify


class WorkerJournalSubmissionDecode(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected=os.environ.get("HIA_WORKER_JOURNAL_SUBMISSION_DECODE_EVIDENCE")
        if selected:
            cls.directory=Path(selected).absolute()/"qualification"
            cls.directory.parent.mkdir(parents=True,exist_ok=True)
        else:
            cls.temporary=tempfile.TemporaryDirectory(prefix="trnm-submission-record-")
            cls.addClassCleanup(cls.temporary.cleanup)
            cls.directory=Path(cls.temporary.name)/"qualification"
        cls.proof,cls.readback=qualify.qualify(cls.directory)

    def test_complete_derived_records_match_actual_original(self):
        p=self.proof
        self.assertTrue(p["original_graph_freshly_built"])
        self.assertTrue(p["original_type_inserted_unchanged"])
        self.assertEqual(p["corpus"]["cases"],24377)
        self.assertEqual(p["comparisons"]["selfhost"]["cases"],24377)
        self.assertEqual(p["comparisons"]["direct"]["cases"],24369)
        self.assertEqual(p["comparisons"]["selfhost"]["success"],5402)
        self.assertEqual(p["comparisons"]["direct"]["success"],5396)
        for backend in ("direct","selfhost"):
            self.assertEqual(p["comparisons"][backend]["differences"],0)
            self.assertEqual(p["comparisons"][backend]["unexpected_token_checks"],2140)

    def test_full_width_fields_sequence_order_and_unbounded_ignored_values(self):
        self.assertEqual(self.proof["corpus"]["groups"],
                         {"ordinary":24224,"pipeline":137,"depth":6,
                          "large":2,"wide":6,"full-domain":2})
        self.assertFalse(self.proof["runtime_host_business_proxy"])
        self.assertEqual(self.proof["decoding_operation"],
                         "serde_json::from_str::<SubmissionRecord>")
        self.assertFalse(self.proof["private_journal_io_replaced"])
        self.assertFalse(self.proof["outer_error_context_composed"])

    def test_actual_native_decoder_output_directly_enters_fresh_serializer(self):
        p=self.proof
        self.assertTrue(p["fresh_native_serializer_composition"])
        self.assertEqual(p["serialization_operation"],"serde_json::to_vec")
        self.assertEqual(p["corpus"]["pipeline_cases"],137)
        self.assertEqual(p["comparisons"]["pipeline"],
                         {"cases":137,"success":137,"errors":0,"unexpected_token_checks":0,
                          "private_utf8_refusals":0,"differences":0})

    def test_short_live_buffers_and_str_precondition_preserve_outputs(self):
        p=self.proof
        self.assertEqual(p["capacity_calls"],30)
        self.assertTrue(p["utf8_str_precondition_checked"])
        self.assertEqual(p["comparisons"]["selfhost"]["private_utf8_refusals"],1766)
        self.assertEqual(p["comparisons"]["direct"]["private_utf8_refusals"],1765)
        self.assertFalse(p["historical_held_gates_changed"])
        self.assertFalse(p["independent_dynamic_loader_gate_closed"])

    def test_actual_full_domain_inputs_have_no_added_parser_cap(self):
        self.assertEqual(self.proof["corpus"]["largest_input"],(64<<20)+1)
        self.assertEqual(self.proof["corpus"]["groups"]["full-domain"],2)
        self.assertIsNone(self.proof["selfhost_semantic_input_limit"])
        self.assertEqual(self.proof["direct_foreign_span_limit"],1<<20)

    def test_complete_provenance_and_independent_readback(self):
        p=self.proof
        self.assertEqual(len(p["offline_controls"]),10)
        self.assertTrue(all(row["refused"] for row in p["offline_controls"]))
        self.assertEqual(self.readback["status"],"INDEPENDENT_COMPLETE_READBACK_PASS")
        self.assertEqual(self.readback["native_pipeline_cases"],137)
        self.assertFalse(p["whole_worker_native"])
        self.assertFalse(p["rust_retired"])
        self.assertFalse(p["production_activation"])


if __name__=="__main__":
    unittest.main()

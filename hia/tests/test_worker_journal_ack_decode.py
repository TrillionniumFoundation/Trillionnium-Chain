"""Full original-derived AckRecord vs actual Direct and Selfhost products."""
import os
from pathlib import Path
import tempfile
import unittest

from hia.platform.worker_journal_ack_decode import qualify


class WorkerJournalAckDecode(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected=os.environ.get("HIA_WORKER_JOURNAL_ACK_DECODE_EVIDENCE")
        if selected:
            cls.directory=Path(selected).absolute()/"qualification"
            cls.directory.parent.mkdir(parents=True,exist_ok=True)
        else:
            cls.temporary=tempfile.TemporaryDirectory(prefix="trnm-ack-record-")
            cls.addClassCleanup(cls.temporary.cleanup)
            cls.directory=Path(cls.temporary.name)/"qualification"
        cls.proof,cls.readback=qualify.qualify(cls.directory)

    def test_complete_derived_records_match_actual_original(self):
        proof=self.proof
        self.assertTrue(proof["original_graph_freshly_built"])
        self.assertTrue(proof["original_type_inserted_unchanged"])
        self.assertEqual(proof["corpus"]["cases"],16832)
        self.assertEqual(proof["comparisons"]["selfhost"]["cases"],16832)
        self.assertEqual(proof["comparisons"]["direct"]["cases"],16824)
        self.assertEqual(proof["comparisons"]["selfhost"]["differences"],0)
        self.assertEqual(proof["comparisons"]["direct"]["differences"],0)
        self.assertGreater(proof["comparisons"]["selfhost"]["success"],5000)
        self.assertGreater(proof["comparisons"]["selfhost"]["unexpected_token_checks"],100)

    def test_full_width_integer_strings_and_unbounded_ignored_values(self):
        self.assertEqual(self.proof["corpus"]["groups"],
                         {"ordinary":16816,"depth":6,"large":2,"wide":6,"full-domain":2})
        self.assertEqual(self.proof["corpus"]["largest_input"],(64<<20)+1)
        self.assertIsNone(self.proof["selfhost_semantic_input_limit"])
        self.assertFalse(self.proof["runtime_host_business_proxy"])

    def test_short_live_buffers_preserve_output_and_scratch(self):
        self.assertEqual(self.proof["capacity_calls"],24)
        self.assertFalse(self.proof["historical_held_gates_changed"])
        self.assertFalse(self.proof["independent_dynamic_loader_gate_closed"])

    def test_complete_provenance_and_independent_readback(self):
        self.assertEqual(len(self.proof["offline_controls"]),8)
        self.assertTrue(all(row["refused"] for row in self.proof["offline_controls"]))
        self.assertEqual(self.readback["status"],"INDEPENDENT_COMPLETE_READBACK_PASS")
        self.assertFalse(self.proof["whole_worker_native"])
        self.assertFalse(self.proof["rust_retired"])


if __name__=="__main__":
    unittest.main()

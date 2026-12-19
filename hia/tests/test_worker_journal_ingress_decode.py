import os
from pathlib import Path
import tempfile
import unittest
from hia.platform.worker_journal_ingress_decode import qualify

class WorkerJournalIngressDecode(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        destination=os.environ.get("HIA_WORKER_JOURNAL_INGRESS_DECODE_EVIDENCE")
        cls.temporary=None
        if destination is None:
            cls.temporary=tempfile.TemporaryDirectory(prefix="trnm-genuine-ingress-decode-")
            root=Path(cls.temporary.name)
        else:
            root=Path(destination);root.mkdir(parents=True,exist_ok=True)
        cls.directory=root/"qualification"
        cls.proof,cls.readback=qualify.qualify(cls.directory)
    @classmethod
    def tearDownClass(cls):
        if cls.temporary is not None:cls.temporary.cleanup()
    def test_complete_derived_records_match_actual_original(self):
        self.assertEqual(self.proof["status"],"COMPLETE_ORIGINAL_DIRECT_SELFHOST_PASS")
        self.assertEqual(self.proof["corpus"]["cases"],17869)
        self.assertEqual(self.proof["comparisons"]["direct"]["cases"],17861)
        self.assertEqual(self.proof["comparisons"]["selfhost"]["cases"],17869)
        for comparison in self.proof["comparisons"].values():
            self.assertEqual(comparison["differences"],0)
            self.assertGreater(comparison["success"],14000)
            self.assertGreater(comparison["errors"],3000)
            self.assertGreater(comparison["unexpected_token_checks"],800)
    def test_full_width_nested_and_unbounded_ignored_values(self):
        groups=self.proof["corpus"]["groups"]
        self.assertEqual(groups["optional-mask"],8256)
        self.assertEqual(groups["field-order"],6084)
        self.assertEqual(groups["depth"],12)
        self.assertEqual(groups["wide"],6)
        self.assertEqual(groups["full-domain"],2)
        self.assertEqual(self.proof["corpus"]["largest_input"],64*1024*1024+1)
        self.assertIsNone(self.proof["selfhost_semantic_input_limit"])
        self.assertEqual(self.proof["typed_wire_magic"],"WJINGE01")
        self.assertEqual(self.proof["typed_wire_count"],1)
    def test_short_live_buffers_preserve_output_and_scratch(self):
        self.assertEqual(self.proof["capacity_calls"],24)
    def test_complete_provenance_and_independent_readback(self):
        self.assertEqual(self.readback["status"],"INDEPENDENT_COMPLETE_READBACK_PASS")
        self.assertEqual(self.proof["source_before"],self.proof["source_after"])
        self.assertTrue(self.proof["original_graph_freshly_built"])
        self.assertTrue(self.proof["original_type_inserted_unchanged"])
        self.assertTrue(self.proof["business_semantics_in_genuine_hia"])
        self.assertEqual(len(self.proof["offline_controls"]),8)
        self.assertTrue(all(row["refused"] and not row["modified_executable_executed"]
                            for row in self.proof["offline_controls"]))
        self.assertFalse(self.proof["runtime_host_business_proxy"])
        self.assertFalse(self.proof["whole_worker_native"])
        self.assertFalse(self.proof["rust_retired"])
        self.assertFalse(self.proof["historical_held_gates_changed"])
        self.assertFalse(self.proof["independent_dynamic_loader_gate_closed"])

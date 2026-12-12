"""Complete closed typed reads, genuine HIA decoders and ordinary owned callers."""
from pathlib import Path
import json
import os
import tempfile
import unittest
from hia.platform.worker_journal_typed_read import contract
from hia.platform.worker_journal_typed_read.qualify import qualify
from hia.platform.worker_journal_typed_read.verification import summary_shape
from hia.platform.elf_object_storage import verify_retained

class WorkerJournalTypedReadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected=os.environ.get("TRNM_JOURNAL_TYPED_READ_EVIDENCE")
        cls.output=Path(selected).resolve() if selected else Path(tempfile.mkdtemp(prefix="trnm-journal-typed-read-"))/"qualification"
        cls.proof=qualify(cls.output)
        cls.rows={row["name"]:row["comparison"] for row in cls.proof["cases"]}

    def test_complete_original_native_values_and_full_domain(self):
        self.assertEqual(self.proof["closed_types"],["AckRecord","MessageIngressRecord"])
        self.assertGreaterEqual(self.proof["case_pairs"],400)
        self.assertEqual(self.rows["ack-record-limit-100000"]["records"],100000)
        one=self.rows["ack-exact64mib-string"]
        self.assertTrue(one["ok"])
        self.assertEqual((one["records"],one["raw_bytes"]),(1,64<<20))
        many=self.rows["ingress-exact64mib-100000-records"]
        self.assertTrue(many["ok"])
        self.assertEqual((many["records"],many["raw_bytes"]),(100000,64<<20))
        self.assertGreater(many["blob_bytes"],64<<20)
        for kind in (1,2):
            self.assertTrue(self.rows[str(kind)+"-wide-unicode-string"]["ok"])
            self.assertGreater(self.rows[str(kind)+"-wide-unicode-string"]["raw_bytes"],1<<20)

    def test_reader_precedence_and_first_typed_error(self):
        for prefix in ("ack-","ingress-"):
            self.assertEqual(self.rows[prefix+"invalid-utf8-precedes-typed"]["status"],6<<32)
            self.assertEqual(self.rows[prefix+"incomplete-precedes-utf8"]["status"],(3<<32)|9)
            self.assertEqual(self.rows[prefix+"first-typed-error"]["outer_words"][3],2)
            self.assertEqual(self.rows[prefix+"first-typed-error"]["original_error_chain"][0],
                             "invalid worker journal record")
            self.assertTrue(self.rows[prefix+"ignored-overflow"]["ok"])
            self.assertTrue(self.rows[prefix+"ignored-depth10000"]["ok"])
            self.assertTrue(self.rows[prefix+"ignored-object3000"]["ok"])
            self.assertEqual(self.rows[prefix+"filesystem-locked"]["status"],(3<<32)|5)
        for kind in (1,2):
            self.assertEqual(self.rows[str(kind)+"-record-cap-before-json"]["status"],(3<<32)|10)
            self.assertEqual(self.rows[str(kind)+"-utf8-before-record-cap"]["status"],6<<32)
            self.assertEqual(self.rows[str(kind)+"-incomplete-before-record-cap"]["status"],(3<<32)|9)
            self.assertEqual(self.rows[str(kind)+"-byte-cap-before-incomplete-json"]["status"],(3<<32)|8)

    def test_ordinary_protocol_and_persistent_closed_types(self):
        self.assertEqual(self.proof["ordinary_protocol_pairs"],20)
        self.assertEqual(self.proof["persistent_stream_pairs"],1)
        self.assertEqual(self.proof["persistent_stream_requests"],6)
        stream=json.loads((self.output/"stream/report.json").read_bytes())
        self.assertEqual({row["comparison"]["kind"] for row in stream["results"]},{1,2})
        self.assertTrue(any(not row["comparison"]["ok"] for row in stream["results"]))

    def test_actual_c11_cpp17_owned_api(self):
        self.assertEqual(self.proof["consumer_executions"],4)
        self.assertEqual(self.proof["consumer_calls"],72)
        for name in ("c11-O0","c11-O2","cpp17-O0","cpp17-O2"):
            row=json.loads((self.output/"consumers"/name/"consumer.stdout.raw").read_bytes())
            self.assertEqual(row,{"status":"PASS","ordinary_public_calls":18,"kinds":2})

    def test_exact_constructor_components_and_object_storage(self):
        native=self.output/"native"
        owner=(native/"owner.o").read_bytes()
        self.assertEqual(contract.digest(owner),contract.OWNER_OBJECT_SHA256)
        self.assertEqual(verify_retained(native/"reference/object-storage"),owner)
        self.assertEqual((native/"reference/reference.o").read_bytes(),
                         (native/"reference/object-storage/assembled.o").read_bytes())
        self.assertEqual(contract.digest((native/"wjt_plan/owner.o").read_bytes()),contract.PLANNER_SHA256)
        self.assertEqual(set(self.proof["native"]["renames"]),{"wjt_plan","wjt_ack","wjt_ingress"})
        self.assertTrue(self.proof["genuine_hia_planner_and_typed_decoders"])
        self.assertFalse(self.proof["runtime_host_business_proxy"])

    def test_retained_complete_observations_and_scope(self):
        checked=json.loads((self.output/"verification.json").read_bytes())
        self.assertEqual(checked["status"],"PASS")
        self.assertEqual(checked["case_pairs"],self.proof["case_pairs"])
        self.assertEqual(checked["source_inputs"],len(self.proof["source_inputs"]))
        self.assertFalse(checked["native_code_executed_by_readback"])
        self.assertFalse(checked["historical_loader_hold_resolved"])
        summary_shape(self.proof)
        for key,value in (("schema","trnm.worker-journal-typed-read-qualification.v1"),
                          ("dependency_profile",{})):
            with self.subTest(field=key),self.assertRaises(ValueError):
                summary_shape(dict(self.proof,**{key:value}))
        for key,value in (("case_pairs",self.proof["case_pairs"]-1),("consumer_calls",71),
                          ("historical_loader_hold_resolved",True),
                          ("independent_dynamic_loader_qualification",True),("whole_worker_native",True),
                          ("production_activation",True)):
            with self.subTest(field=key),self.assertRaises(ValueError):
                summary_shape(dict(self.proof,**{key:value}))

if __name__=="__main__":
    unittest.main()

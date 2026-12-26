"""Deterministic fresh readback controls, not execution or payment receipts."""
import copy
import tempfile
import unittest
from pathlib import Path

from dev_circuit_evaluation import digest, record, sha, read
from dev_paired_performance_readback import paired_performance, semantic_sources, score_receipt


class FreshPairedReadback(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.job = Path(self.tmp.name)
        self.models = {"parent": "1"*64, "candidate": "2"*64}
        self.source = {"data.py": "3"*64, "runner.py": "4"*64}
        self.tasks = []
        for panel in ("future", "retention"):
            t = {"task_id": panel, "record_id": "record-"+panel,
                 "task": {"input": "local fixture "+panel, "verifier": {"name":"json_artifact", "version":"1", "parameters":{"expected":{"value":1}}}}}
            self.tasks.append(t)
        self.request = {"parent":{"schema":"hepta.frozen-circuit-bundle.v1"},
                        "future":[self.tasks[0]],"retention":[self.tasks[1]]}
        self.admission = {"parent":self.models["parent"],"pins":{"candidate":self.models["candidate"],"request":digest(self.request)},"evaluated_examples":4}
        record(self.job / "SOURCE.json", [{"path":k,"sha256":v} for k,v in self.source.items()])
        self.rows = {}
        for arm, pid in (("parent", 101),("candidate", 102)):
            self.rows[arm] = []
            (self.job/"evaluation"/arm).mkdir(parents=True)
            for i, task in enumerate(self.tasks):
                succeeds = (arm == "candidate" or i == 1)
                answer = '{"value":1}' if succeeds else '{"value":0}'
                p = {"answer":answer,"input_sha256":sha(task["task"]["input"].encode()), "pid":pid,
                     "loaded_model_digest":self.models[arm],"rendered_input_sha256":sha(("render:"+task["task"]["input"]).encode()),"input_tokens":4}
                o = {"schema":"hepta.cell-experiments.semantic-receipt.v1","record_id":task["record_id"],
                     "input_sha256":p["input_sha256"],"answer_sha256":sha(answer.encode()),"verifier":["json_artifact","1"],
                     "verifier_source_sha256":self.source["data.py"],"parameters_sha256":digest(task["task"]["verifier"]["parameters"]),
                     "result":{"success":succeeds,"reason":"structure_equal" if succeeds else "structure_mismatch"},
                     "student_execution_claimed":False,"production_eligible":False}
                o["receipt_sha256"] = digest(o)
                o["success"] = succeeds
                self.rows[arm].append({"panel":task["task_id"],"task_id":task["task_id"],"task_sha256":digest(task),
                                       "input_ids_sha256":sha(("tokens:"+task["task"]["input"]).encode()),"prediction":p,"outcome":o})
        self.result = {"schema":"hepta.paired-cold.result.v1","evaluation_order":["future","retention"],
                       "circuit_loaded":True,"external_teacher_calls_by_runner":0,"authenticated_users_established":False,
                       "prospective_arrival_authenticated":False,"production_adoption":False,"settlement":False,
                       "request_sha256":self.admission["pins"]["request"],"counts":{"future":{"neither":0,"parent_only":0,"candidate_only":1,"both":0},
                       "retention":{"neither":0,"parent_only":0,"candidate_only":0,"both":1}},
                       "future_success_count_delta":1,"old_parent_successes_preserved":True}
        self.publish_fixture()

    def publish_fixture(self):
        self.result["cold_receipts"] = []
        for arm, pid in (("parent", 101),("candidate", 102)):
            base = self.job / "evaluation" / arm
            for index,row in enumerate(self.rows[arm]):
                p = base / f"{index:04d}.json"
                if p.exists(): p.unlink()
                record(p,row)
            receipt = {"arm":arm,"pid":pid,"model_digest":self.models[arm],"request_sha256":self.result["request_sha256"],
                       "row_hashes":[digest(row) for row in self.rows[arm]]}
            p = base / "END.json"
            if p.exists(): p.unlink()
            record(p,receipt)
            self.result["cold_receipts"].append(receipt)

    def check(self):
        return paired_performance(self.job,self.admission,self.request,self.result)

    def test_complete_regraded_rows(self):
        value = self.check()
        self.assertEqual(value["future_success_count_delta"],1)
        self.assertTrue(value["old_parent_successes_preserved"])
        self.assertTrue(all(r["answers_regraded"] for r in value["rows"]))
        for key in ("prospective_arrival_authenticated","actual_consumer_use_verified","production_adoption","learning_improvement_bonus"):
            self.assertIs(value[key],False)

    def test_duplicate_source_path_refused(self):
        entry = {"path":"data.py","sha256":"3"*64}
        with self.assertRaisesRegex(ValueError,"semantic source entry"):
            semantic_sources([entry, entry])

    def test_wrong_registered_callback_rehashed_refused(self):
        row = self.rows["candidate"][0]
        o = row["outcome"]; o["verifier_source_sha256"] = self.source["runner.py"]
        o["receipt_sha256"] = digest({k:v for k,v in o.items() if k not in ("receipt_sha256","success")})
        self.publish_fixture()
        with self.assertRaisesRegex(ValueError,"registered implementation"): self.check()

    def test_rehashed_incorrect_semantic_success_refused(self):
        row = self.rows["parent"][0]
        o = row["outcome"]; o["result"] = {"success":True,"reason":"structure_equal"}; o["success"]=True
        o["receipt_sha256"] = digest({k:v for k,v in o.items() if k not in ("receipt_sha256","success")})
        self.publish_fixture()
        with self.assertRaisesRegex(ValueError,"answer replay"): self.check()

    def test_mismatched_effective_input_refused(self):
        self.rows["candidate"][0]["input_ids_sha256"]="a"*64
        self.publish_fixture()
        with self.assertRaisesRegex(ValueError,"effective inputs"): self.check()

    def test_repeated_effective_tokens_refused(self):
        for arm in self.rows:
            self.rows[arm][1]["input_ids_sha256"]=self.rows[arm][0]["input_ids_sha256"]
        self.publish_fixture()
        with self.assertRaisesRegex(ValueError,"repeated model input"): self.check()

    def test_claimed_authority_refused(self):
        self.result["settlement"]=True
        with self.assertRaisesRegex(ValueError,"evaluation scope"): self.check()

    def test_aggregate_tamper_refused(self):
        self.result["future_success_count_delta"]=2
        with self.assertRaisesRegex(ValueError,"aggregate"): self.check()

    def test_row_not_matching_commitment_refused(self):
        p=self.job/"evaluation"/"parent"/"0000.json"
        row=read(p);row["prediction"]["answer"]="changed";p.unlink();record(p,row)
        with self.assertRaisesRegex(ValueError,"cold row"): self.check()

    def test_rehashed_repeated_task_refused(self):
        self.request["retention"][0]["task_id"]="future"
        with self.assertRaisesRegex(ValueError,"repeated task"): self.check()


if __name__ == "__main__":
    unittest.main()

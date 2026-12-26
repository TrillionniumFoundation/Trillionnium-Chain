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
        self.bundles = {arm: {
            "schema": "hepta.frozen-circuit-bundle.v1",
            "router": {"graphs": [
                {"graph_id": "relay", "path": ["first", "last"], "edges": ["answer"]},
                {"graph_id": "disconnected", "path": ["first", "last"], "edges": []},
            ]},
            "models": {cell: {"synthetic": arm + ":" + cell} for cell in ("first", "last")},
            "budget": {"model_calls": 2, "max_input_tokens_per_call": 8,
                       "max_output_tokens_per_call": 8, "max_relay_bytes": 16},
        } for arm in ("parent", "candidate")}
        self.models = {arm: digest(bundle) for arm, bundle in self.bundles.items()}
        self.source = {"data.py": "3"*64, "runner.py": "4"*64}
        self.tasks = []
        for panel in ("future", "retention"):
            t = {"task_id": panel, "record_id": "record-"+panel,
                 "task": {"input": "local fixture "+panel, "verifier": {"name":"json_artifact", "version":"1", "parameters":{"expected":{"value":1}}}}}
            self.tasks.append(t)
        self.request = {**self.bundles, "future":[self.tasks[0]],"retention":[self.tasks[1]]}
        self.admission = {"parent":self.models["parent"],"pins":{"candidate":self.models["candidate"],"request":digest(self.request)},"evaluated_examples":4}
        record(self.job / "SOURCE.json", [{"path":k,"sha256":v} for k,v in self.source.items()])
        self.rows = {}
        for arm, pid in (("parent", 101),("candidate", 102)):
            self.rows[arm] = []
            (self.job/"evaluation"/arm).mkdir(parents=True)
            for i, task in enumerate(self.tasks):
                succeeds = (arm == "candidate" or i == 1)
                answer = '{"value":1}' if succeeds else '{"value":0}'
                bundle = self.bundles[arm]
                prompt = task["task"]["input"]
                messages = [{"role": "user", "content": prompt}]
                nodes = []
                for slot, cell in enumerate(("first", "last")):
                    rendered = "render:" + prompt + (":relay" if slot else "")
                    ids = [i+1, 99] if slot else [i+1]
                    output = {"answer": answer if slot else "relay", "pid": pid,
                              "loaded_model_digest": digest(bundle["models"][cell]),
                              "external_effect_executed": False,
                              "message_protocol": "native_chat_v2",
                              "input_sha256": sha(prompt.encode()),
                              "rendered_input": rendered, "rendered_input_sha256": sha(rendered.encode()),
                              "input_ids": ids, "input_ids_sha256": digest(ids), "input_tokens": len(ids),
                              "output_ids": [43 if slot else 42], "output_tokens": 1,
                              "finish_reason": "max_tokens", "eos_seen": False, "max_new_tokens": 1}
                    request = {"input": prompt, "messages": copy.deepcopy(messages)}
                    if slot:
                        request["messages"].append({"role": "tool", "content": "relay"})
                    nodes.append({"slot": slot, "cell_id": cell, "request": request, "output": output})
                first, last = nodes[0]["output"], nodes[-1]["output"]
                p = {**last, **{key: copy.deepcopy(first[key]) for key in (
                    "input_sha256", "rendered_input_sha256", "input_tokens",
                    "input_ids", "input_ids_sha256", "rendered_input")},
                    "loaded_model_digest": self.models[arm], "elapsed_seconds": 0.0,
                    "time_scope": "route and both local generations; excludes model load",
                    "circuit_trace": {"profile": "local_last_answer_v1", "graph": copy.deepcopy(bundle["router"]["graphs"][0]),
                                      "route": {"graph_id": "relay"}, "nodes": nodes,
                                      "cost": {"model_calls": 2, "input_tokens": 3, "output_tokens": 2}}}
                o = {"schema":"hepta.cell-experiments.semantic-receipt.v1","record_id":task["record_id"],
                     "input_sha256":p["input_sha256"],"answer_sha256":sha(answer.encode()),"verifier":["json_artifact","1"],
                     "verifier_source_sha256":self.source["data.py"],"parameters_sha256":digest(task["task"]["verifier"]["parameters"]),
                     "result":{"success":succeeds,"reason":"structure_equal" if succeeds else "structure_mismatch"},
                     "student_execution_claimed":False,"production_eligible":False}
                o["receipt_sha256"] = digest(o)
                o["success"] = succeeds
                self.rows[arm].append({"panel":task["task_id"],"task_id":task["task_id"],"task_sha256":digest(task),
                                       "input_ids_sha256":p["input_ids_sha256"],"prediction":p,"outcome":o})
        self.result = {"schema":"hepta.paired-cold.result.v1","evaluation_order":["future","retention"],
                       "circuit_loaded":True,"external_teacher_calls_by_runner":0,"authenticated_users_established":False,
                       "prospective_arrival_authenticated":False,"production_adoption":False,"settlement":False,
                       "request_sha256":self.admission["pins"]["request"],"counts":{"future":{"neither":0,"parent_only":0,"candidate_only":1,"both":0},
                       "retention":{"neither":0,"parent_only":0,"candidate_only":0,"both":1}},
                       "future_success_count_delta":1,"old_parent_successes_preserved":True,
                       "measured_circuit_work":{arm:{"model_calls":4,"input_tokens":6,"output_tokens":4}
                                                for arm in ("parent","candidate")}}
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


    def circuit_work(self, prediction, bundle):
        from dev_paired_performance_readback import circuit_work_from_rows
        return circuit_work_from_rows(prediction, bundle)

    def replay_changed_row(self, change, *, arms=("parent",)):
        for arm in arms:
            change(self.rows[arm][0])
        self.publish_fixture()
        return self.check()

    def test_outer_answer_and_generation_fields_come_from_the_last_cell(self):
        for field, value in (("answer", "forged answer"), ("output_ids", [99]),
                             ("output_tokens", 0), ("finish_reason", "forged reason"),
                             ("eos_seen", True), ("max_new_tokens", 2)):
            with self.subTest(field=field):
                prediction = copy.deepcopy(self.rows["parent"][0]["prediction"])
                prediction[field] = value
                with self.assertRaisesRegex(ValueError, "Circuit final prediction differs"):
                    self.circuit_work(prediction, self.request["parent"])

    def test_outer_input_fields_come_from_the_first_cell(self):
        for field, value in (("input_ids", [99]), ("input_ids_sha256", "0" * 64),
                             ("input_tokens", 2), ("input_sha256", "0" * 64),
                             ("rendered_input", "another prompt"),
                             ("rendered_input_sha256", "0" * 64)):
            with self.subTest(field=field):
                prediction = copy.deepcopy(self.rows["parent"][0]["prediction"])
                prediction[field] = value
                with self.assertRaisesRegex(ValueError, "Circuit final prediction differs"):
                    self.circuit_work(prediction, self.request["parent"])

    def test_relay_must_use_the_first_cells_exact_answer(self):
        prediction = copy.deepcopy(self.rows["parent"][0]["prediction"])
        prediction["circuit_trace"]["nodes"][1]["request"]["messages"][-1]["content"] = "substituted"
        with self.assertRaisesRegex(ValueError, "Circuit answer relay differs"):
            self.circuit_work(prediction, self.request["parent"])

    def test_disconnected_graph_cannot_keep_an_answer_message(self):
        prediction = copy.deepcopy(self.rows["parent"][0]["prediction"])
        prediction["circuit_trace"]["graph"] = self.request["parent"]["router"]["graphs"][1]
        with self.assertRaisesRegex(ValueError, "Circuit answer relay differs"):
            self.circuit_work(prediction, self.request["parent"])

    def test_consistent_disconnected_control_has_no_answer_message(self):
        # Structural control only: this edits a synthetic record, not a model.
        prediction = copy.deepcopy(self.rows["parent"][0]["prediction"])
        trace = prediction["circuit_trace"]
        trace["graph"] = self.request["parent"]["router"]["graphs"][1]
        trace["route"]["graph_id"] = trace["graph"]["graph_id"]
        first, last = trace["nodes"][0], trace["nodes"][1]
        last["request"] = copy.deepcopy(first["request"])
        for key in ("input_ids", "input_ids_sha256", "input_tokens", "input_sha256",
                    "rendered_input", "rendered_input_sha256"):
            last["output"][key] = copy.deepcopy(first["output"][key])
        trace["cost"]["input_tokens"] = 2 * first["output"]["input_tokens"]
        work = self.circuit_work(prediction, self.request["parent"])
        self.assertEqual(work, {"model_calls": 2, "input_tokens": 2, "output_tokens": 2})

    def test_relay_must_obey_the_frozen_byte_cap(self):
        prediction = copy.deepcopy(self.rows["parent"][0]["prediction"])
        answer = "x" * (self.request["parent"]["budget"]["max_relay_bytes"] + 1)
        nodes = prediction["circuit_trace"]["nodes"]
        nodes[0]["output"]["answer"] = answer
        nodes[1]["request"]["messages"][-1]["content"] = answer
        with self.assertRaisesRegex(ValueError, "Circuit relay byte budget differs"):
            self.circuit_work(prediction, self.request["parent"])

    def test_each_node_binds_its_rendered_input_bytes(self):
        prediction = copy.deepcopy(self.rows["parent"][0]["prediction"])
        prediction["circuit_trace"]["nodes"][1]["output"]["rendered_input"] = "replaced"
        with self.assertRaisesRegex(ValueError, "Circuit node input identity differs"):
            self.circuit_work(prediction, self.request["parent"])

    def test_rehashing_a_cold_row_cannot_detach_the_scored_answer(self):
        def change(row):
            row["prediction"]["circuit_trace"]["nodes"][-1]["output"]["answer"] = "unscored answer"
        with self.assertRaisesRegex(ValueError, "Circuit final prediction differs"):
            self.replay_changed_row(change)

    def test_rehashed_first_request_cannot_add_uncommitted_messages(self):
        def change(row):
            for node in row["prediction"]["circuit_trace"]["nodes"]:
                node["request"]["messages"].insert(1, {"role": "user", "content": "injected hint"})
        with self.assertRaisesRegex(ValueError, "Circuit task input differs"):
            self.replay_changed_row(change)

    def test_rehashed_row_token_digest_must_match_the_first_cell(self):
        with self.assertRaisesRegex(ValueError, "Circuit task token identity differs"):
            self.replay_changed_row(lambda row: row.update(input_ids_sha256="0" * 64),
                                    arms=("parent", "candidate"))

    def test_circuit_unreported_trace_is_not_a_complete_structural_readback(self):
        self.rows["parent"][0]["prediction"].pop("circuit_trace")
        self.publish_fixture()
        with self.assertRaisesRegex(ValueError, "unsupported retained Circuit work profile"):
            self.check()

    def test_rehashed_circuit_work_must_equal_all_node_rows(self):
        original = copy.deepcopy(self.result["measured_circuit_work"])
        for arm in ("parent", "candidate"):
            for field in ("model_calls", "input_tokens", "output_tokens"):
                with self.subTest(arm=arm, field=field):
                    self.result["measured_circuit_work"] = copy.deepcopy(original)
                    self.result["measured_circuit_work"][arm][field] = 0
                    with self.assertRaisesRegex(ValueError, "paired Circuit work differs from cold node records"):
                        self.check()

    def test_row_cost_must_match_its_complete_node_inventory(self):
        for field in ("model_calls", "input_tokens", "output_tokens"):
            with self.subTest(field=field):
                prediction = copy.deepcopy(self.rows["parent"][0]["prediction"])
                prediction["circuit_trace"]["cost"][field] = 0
                with self.assertRaisesRegex(ValueError, "Circuit row cost differs from node records"):
                    self.circuit_work(prediction, self.request["parent"])
        prediction = copy.deepcopy(self.rows["parent"][0]["prediction"])
        prediction["circuit_trace"]["nodes"].pop()
        with self.assertRaisesRegex(ValueError, "Circuit node inventory differs"):
            self.circuit_work(prediction, self.request["parent"])

    def test_recount_includes_intermediate_model_calls_and_relay_tokens(self):
        for arm in ("parent", "candidate"):
            observed = dict(model_calls=0, input_tokens=0, output_tokens=0)
            for row in self.rows[arm]:
                work = self.circuit_work(row["prediction"], self.request[arm])
                self.assertGreater(work["input_tokens"], row["prediction"]["input_tokens"])
                self.assertGreater(work["output_tokens"], row["prediction"]["output_tokens"])
                for key, value in work.items():
                    observed[key] += value
            self.assertEqual(observed, self.result["measured_circuit_work"][arm])

    def test_plain_rows_remain_valid_without_circuit_specific_fields(self):
        for arm in ("parent", "candidate"):
            self.request[arm] = {"schema": "hepta.experimental-model.v1", "synthetic": arm}
            self.models[arm] = digest(self.request[arm])
            for row in self.rows[arm]:
                row["prediction"].pop("circuit_trace")
                row["prediction"]["loaded_model_digest"] = self.models[arm]
        self.result["circuit_loaded"] = False
        self.result.pop("measured_circuit_work")
        self.admission["parent"] = self.models["parent"]
        self.admission["pins"]["candidate"] = self.models["candidate"]
        self.result["request_sha256"] = self.admission["pins"]["request"] = digest(self.request)
        self.publish_fixture()
        observed = self.check()
        self.assertEqual(observed["future_success_count_delta"], 1)
        self.assertTrue(all(r["answers_regraded"] for r in observed["rows"]))
        self.assertFalse(observed["production_adoption"] or observed["learning_improvement_bonus"])

    def test_node_token_count_must_equal_actual_retained_ids(self):
        for kind in ("input", "output"):
            for value in (0, True, 1.0, "1"):
                with self.subTest(kind=kind, value=value):
                    prediction = copy.deepcopy(self.rows["parent"][0]["prediction"])
                    prediction["circuit_trace"]["nodes"][0]["output"][kind + "_tokens"] = value
                    with self.assertRaisesRegex(ValueError, "Circuit token count differs"):
                        self.circuit_work(prediction, self.request["parent"])



if __name__ == "__main__":
    unittest.main()

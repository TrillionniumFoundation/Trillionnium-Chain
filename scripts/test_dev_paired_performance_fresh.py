"""Deterministic fresh readback controls, not execution or payment receipts."""
import copy
import hashlib
import math
import re
import sys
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
            "router": {"schema": "hepta.prompt-graph-router.v4",
                       "feature_spec": "signed SHA256 lexical hashes of original prompt; L2 normalize; bias=1",
                       "plan": {"feature_dimensions": 16},
                       "weights": [[0.0] * 17, [0.0] * 17],
                       "graphs": [
                {"graph_id": "connected", "path": ["first", "last"], "edges": ["answer"]},
                {"graph_id": "disconnected", "path": ["first", "last"], "edges": []},
            ]},
            "models": {cell: {"synthetic": arm + ":" + cell, "runtime": {"max_new_tokens": 1}}
                       for cell in ("first", "last")},
            "budget": {"model_calls": 2, "max_input_tokens_per_call": 8,
                       "max_output_tokens_per_call": 8, "max_relay_bytes": 16},
        } for arm in ("parent", "candidate")}
        for bundle in self.bundles.values():
            bundle["router_sha256"] = digest(bundle["router"])
        self.models = {arm: digest(bundle) for arm, bundle in self.bundles.items()}
        self.source = {"data.py": "3"*64, "runner.py": "4"*64}
        self.tasks = []
        for panel in ("future", "retention"):
            t = {"task_id": panel, "record_id": "record-"+panel,
                 "task": {"input": "alpha" if panel == "future" else "bravo", "verifier": {"name":"json_artifact", "version":"1", "parameters":{"expected":{"value":1}}}}}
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
                    ids = [i+1, 99, 100, 101, 102] if slot else [i+1]
                    output = {"answer": answer if slot else "relay", "pid": pid,
                              "loaded_model_digest": digest(bundle["models"][cell]),
                              "external_effect_executed": False,
                              "message_protocol": "native_chat_v2",
                              "input_sha256": sha(prompt.encode()),
                              "rendered_input": rendered, "rendered_input_sha256": sha(rendered.encode()),
                              "input_ids": ids, "input_ids_sha256": digest(ids), "input_tokens": len(ids),
                              "output_ids": [43 if slot else 42], "output_tokens": 1,
                              "finish_reason": "max_new_tokens", "eos_seen": False, "max_new_tokens": 1,
                              "eos_token_id": 2, "hit_output_limit": True,
                              "elapsed_seconds": 0.125 if slot == 0 else 0.25}
                    request = {"input": prompt, "messages": copy.deepcopy(messages)}
                    if slot:
                        request["messages"].append({"role": "tool", "content": "relay"})
                    nodes.append({"slot": slot, "cell_id": cell, "request": request, "output": output})
                first, last = nodes[0]["output"], nodes[-1]["output"]
                # Independent synthetic lexical features. The fixture's two
                # zero weight rows tie exactly; the lexical graph ID wins.
                tokens = re.findall(r"[a-z_]+|\d+|[^\s]", prompt.lower())
                counts = [0] * 16
                for token in tokens:
                    h = hashlib.sha256(token.encode()).digest()
                    counts[int.from_bytes(h[:4], "big") % 16] += 1 if h[4] & 1 else -1
                norm = math.sqrt(sum(v*v for v in counts))
                features = [v/norm if norm else 0.0 for v in counts] + [1.0]
                route = {"router_digest": bundle["router_sha256"], "graph_id": "connected",
                         "features_digest": digest(features),
                         "reads": "original visible task input only; no final outcome or reference",
                         "scores": [0.0, 0.0], "cost": {"prompt_bytes": len(prompt.encode()),
                             "lexical_hashes": len(tokens), "score_dot_mac": 34,
                             "wall_seconds": 0.015625, "cpu_seconds": 0.015625,
                             "full_operation_count_known": False}}
                p = {**last, **{key: copy.deepcopy(first[key]) for key in (
                    "input_sha256", "rendered_input_sha256", "input_tokens",
                    "input_ids", "input_ids_sha256", "rendered_input")},
                    "loaded_model_digest": self.models[arm], "elapsed_seconds": 0.5,
                    "time_scope": "route and both local generations; excludes model load",
                    "circuit_trace": {"profile": "local_last_answer_v1", "graph": copy.deepcopy(bundle["router"]["graphs"][0]),
                                      "route": route, "nodes": nodes,
                                      "cost": {"model_calls": 2, "input_tokens": 6, "output_tokens": 2,
                                               "provider_seconds": 0.375, "verifier_calls": 0}}}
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
                        "measured_circuit_work":{arm:{"model_calls":4,"input_tokens":12,"output_tokens":4}
                                                for arm in ("parent","candidate")}}
        self.publish_fixture()
        self.original = copy.deepcopy(self.rows["parent"][0]["prediction"])
        self.prediction = copy.deepcopy(self.original)
        self.bundle = copy.deepcopy(self.request["parent"])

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
        # Structural control only: the independent router check now requires
        # the declared disconnected path to win under this synthetic bundle.
        bundle = copy.deepcopy(self.request["parent"])
        bundle["router"]["weights"][1][-1] = 1.0
        bundle["router_sha256"] = digest(bundle["router"])
        prediction = copy.deepcopy(self.original)
        prediction["loaded_model_digest"] = digest(bundle)
        trace = prediction["circuit_trace"]
        trace["graph"] = bundle["router"]["graphs"][1]
        trace["route"]["graph_id"] = trace["graph"]["graph_id"]
        trace["route"]["router_digest"] = bundle["router_sha256"]
        trace["route"]["scores"] = [0.0, 1.0]
        first, last = trace["nodes"][0], trace["nodes"][1]
        last["request"] = copy.deepcopy(first["request"])
        for key in ("input_ids", "input_ids_sha256", "input_tokens", "input_sha256",
                    "rendered_input", "rendered_input_sha256"):
            last["output"][key] = copy.deepcopy(first["output"][key])
        trace["cost"]["input_tokens"] = 2 * first["output"]["input_tokens"]
        work = self.circuit_work(prediction, bundle)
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



    def change_node_output(self, prediction, slot, changes):
        """Keep the outer last-slot summary coherent when forging a cold node."""
        prediction["circuit_trace"]["nodes"][slot]["output"].update(changes)
        if slot == 1:
            prediction.update(changes)

    def test_each_cell_uses_its_frozen_generation_limit(self):
        for slot in (0, 1):
            for limit in (2, True, 1.0):
                with self.subTest(slot=slot, limit=limit):
                    prediction = copy.deepcopy(self.original)
                    self.change_node_output(prediction, slot, {"max_new_tokens": limit})
                    with self.assertRaisesRegex(ValueError, "Circuit generation limit differs"):
                        self.circuit_work(prediction, self.request["parent"])

    def test_each_cell_termination_is_derived_from_retained_output_tokens(self):
        changes = ({"finish_reason": "eos_token"}, {"eos_seen": True},
                   {"hit_output_limit": False}, {"eos_seen": 0},
                   {"hit_output_limit": 1}, {"output_ids": [2]})
        for slot in (0, 1):
            for change in changes:
                with self.subTest(slot=slot, change=change):
                    prediction = copy.deepcopy(self.original)
                    self.change_node_output(prediction, slot, change)
                    with self.assertRaisesRegex(ValueError, "Circuit generation termination differs"):
                        self.circuit_work(prediction, self.request["parent"])

    def test_eos_at_the_generation_limit_retains_eos_termination(self):
        # Token/termination consistency only; no tokenizer decoding is asserted.
        prediction = copy.deepcopy(self.original)
        self.change_node_output(prediction, 1, {"output_ids": [2], "finish_reason": "eos_token",
            "eos_seen": True, "hit_output_limit": False})
        self.assertEqual(self.circuit_work(prediction, self.request["parent"]),
                         {"model_calls": 2, "input_tokens": 6, "output_tokens": 2})

    def test_retained_eos_identifier_has_an_exact_integer_type(self):
        for value in (True, 2.0, -1, "2"):
            with self.subTest(value=value):
                prediction = copy.deepcopy(self.original)
                self.change_node_output(prediction, 0, {"eos_token_id": value})
                with self.assertRaisesRegex(ValueError, "Circuit EOS identity differs"):
                    self.circuit_work(prediction, self.request["parent"])

    def test_route_receipt_binds_its_frozen_router_and_executed_graph(self):
        for field, value in (("router_digest", "0" * 64), ("graph_id", "disconnected")):
            with self.subTest(field=field):
                prediction = copy.deepcopy(self.original)
                prediction["circuit_trace"]["route"][field] = value
                with self.assertRaisesRegex(ValueError, "Circuit route identity differs"):
                    self.circuit_work(prediction, self.request["parent"])

    def test_each_node_refuses_invalid_declared_duration(self):
        for slot in (0, 1):
            for value in (-1.0, True, "0", None, float("inf"), float("nan"), 10**400):
                with self.subTest(slot=slot, value=str(value)):
                    prediction = copy.deepcopy(self.prediction)
                    prediction["circuit_trace"]["nodes"][slot]["output"]["elapsed_seconds"] = value
                    with self.assertRaisesRegex(ValueError, "Circuit node timing differs"):
                        self.circuit_work(prediction, self.bundle)

    def test_provider_sum_cannot_be_replaced_while_token_costs_match(self):
        for value in (-1.0, 0.0, 999.0, True, "0", None, float("inf"), float("nan"), 10**400):
            with self.subTest(value=str(value)):
                prediction = copy.deepcopy(self.prediction)
                prediction["circuit_trace"]["cost"]["provider_seconds"] = value
                with self.assertRaisesRegex(ValueError, "Circuit provider timing differs"):
                    self.circuit_work(prediction, self.bundle)

    def test_outer_clock_must_cover_the_serial_generations(self):
        seconds = self.prediction["circuit_trace"]["cost"]["provider_seconds"]
        for value in (-1.0, 0.0, seconds / 2, True, "0", None, float("inf"), float("nan"), 10**400):
            with self.subTest(value=str(value)):
                prediction = copy.deepcopy(self.prediction)
                prediction["elapsed_seconds"] = value
                with self.assertRaisesRegex(ValueError, "Circuit elapsed timing differs"):
                    self.circuit_work(prediction, self.bundle)

    def test_final_slot_profile_does_not_claim_internal_verifier_calls(self):
        for value in (1, -1, False, 0.0, "0", None):
            with self.subTest(value=value):
                prediction = copy.deepcopy(self.prediction)
                prediction["circuit_trace"]["cost"]["verifier_calls"] = value
                with self.assertRaisesRegex(ValueError, "Circuit verifier count differs"):
                    self.circuit_work(prediction, self.bundle)

    def test_finite_individual_clocks_cannot_overflow_the_provider_sum(self):
        prediction = copy.deepcopy(self.prediction)
        for node in prediction["circuit_trace"]["nodes"]:
            node["output"]["elapsed_seconds"] = sys.float_info.max
        prediction["circuit_trace"]["cost"]["provider_seconds"] = sys.float_info.max
        prediction["elapsed_seconds"] = sys.float_info.max
        with self.assertRaisesRegex(ValueError, "Circuit provider timing differs"):
            self.circuit_work(prediction, self.bundle)

    def rebind_router(self):
        self.bundle["router_sha256"] = digest(self.bundle["router"])
        self.prediction["loaded_model_digest"] = digest(self.bundle)
        self.prediction["circuit_trace"]["route"]["router_digest"] = self.bundle["router_sha256"]

    def disconnect(self):
        trace = self.prediction["circuit_trace"]
        trace["graph"] = self.bundle["router"]["graphs"][1]
        trace["route"]["graph_id"] = trace["graph"]["graph_id"]
        first, last = trace["nodes"]
        last["request"] = copy.deepcopy(first["request"])
        for key in ("input_ids", "input_ids_sha256", "input_tokens", "input_sha256",
                    "rendered_input", "rendered_input_sha256"):
            last["output"][key] = copy.deepcopy(first["output"][key])
        trace["cost"]["input_tokens"] = 2 * first["output"]["input_tokens"]

    def test_retained_features_must_come_from_the_original_prompt(self):
        self.prediction["circuit_trace"]["route"]["features_digest"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "Circuit router features differ"):
            self.circuit_work(self.prediction, self.bundle)

    def test_fabricated_scores_cannot_name_a_valid_graph(self):
        self.prediction["circuit_trace"]["route"]["scores"] = [0.125, 0.0]
        with self.assertRaisesRegex(ValueError, "Circuit router score differs"):
            self.circuit_work(self.prediction, self.bundle)

    def test_graph_membership_does_not_override_the_router_tie_break(self):
        self.disconnect()
        with self.assertRaisesRegex(ValueError, "Circuit router selection differs"):
            self.circuit_work(self.prediction, self.bundle)

    def test_cost_counters_and_scope_are_recomputed(self):
        original = copy.deepcopy(self.prediction)
        for key, value in (("prompt_bytes", 6), ("lexical_hashes", 2), ("score_dot_mac", 33),
                           ("prompt_bytes", 5.0), ("lexical_hashes", True),
                           ("full_operation_count_known", True)):
            with self.subTest(key=key, value=value):
                self.prediction = copy.deepcopy(original)
                self.prediction["circuit_trace"]["route"]["cost"][key] = value
                with self.assertRaisesRegex(ValueError, "Circuit router cost differs"):
                    self.circuit_work(self.prediction, self.bundle)

    def test_router_cannot_declare_reference_or_outcome_access(self):
        self.prediction["circuit_trace"]["route"]["reads"] = "reference answer"
        with self.assertRaisesRegex(ValueError, "Circuit router input scope differs"):
            self.circuit_work(self.prediction, self.bundle)

    def test_routing_times_are_finite_nonnegative_numbers(self):
        original = copy.deepcopy(self.prediction)
        for key in ("wall_seconds", "cpu_seconds"):
            for value in (-1.0, True, "0"):
                with self.subTest(key=key, value=value):
                    self.prediction = copy.deepcopy(original)
                    self.prediction["circuit_trace"]["route"]["cost"][key] = value
                    with self.assertRaisesRegex(ValueError, "Circuit router timing differs"):
                        self.circuit_work(self.prediction, self.bundle)

    def test_refrozen_invalid_numeric_router_is_not_accepted(self):
        original = copy.deepcopy(self.bundle)
        cases = (("width", True), ("width", 17), ("weights", [[0.0] * 17]),
                 ("weights", [[False] * 17, [0.0] * 17]),
                 ("weights", [["0.0"] * 17, [0.0] * 17]))
        for field, value in cases:
            with self.subTest(field=field, value=value):
                self.bundle = copy.deepcopy(original)
                if field == "width":
                    self.bundle["router"]["plan"]["feature_dimensions"] = value
                else:
                    self.bundle["router"]["weights"] = value
                self.rebind_router()
                with self.assertRaisesRegex(ValueError, "Circuit router numeric contract differs"):
                    self.circuit_work(self.prediction, self.bundle)

    def test_close_distinct_scores_cannot_claim_a_numerically_stable_route(self):
        # The visible one-token prompt has one +/-1 feature. Make that term
        # +1 and add a unit bias; the two distinct exact sums round to 2.0.
        import hashlib
        token = self.prediction["circuit_trace"]["nodes"][0]["request"]["input"]
        hashed = hashlib.sha256(token.encode()).digest()
        column, sign = int.from_bytes(hashed[:4], "big") % 16, 1 if hashed[4] & 1 else -1
        for row in self.bundle["router"]["weights"]:
            row[column], row[-1] = float(sign), 1.0
        self.bundle["router"]["weights"][1][-1] += 2**-52
        self.rebind_router()
        self.prediction["circuit_trace"]["route"]["scores"] = [2.0, 2.0]
        with self.assertRaisesRegex(ValueError, "Circuit router winner is numerically ambiguous"):
            self.circuit_work(self.prediction, self.bundle)

    def test_clearly_separated_disconnected_router_is_a_valid_control(self):
        self.bundle["router"]["weights"][1][-1] = 1.0
        self.rebind_router()
        self.disconnect()
        self.prediction["circuit_trace"]["route"]["scores"] = [0.0, 1.0]
        self.assertEqual(self.circuit_work(self.prediction, self.bundle),
                         {"model_calls": 2, "input_tokens": 2, "output_tokens": 2})

    def test_synthetic_four_rows_retain_original_provider_cost_and_elapsed_bound(self):
        for arm in ("parent", "candidate"):
            for row in self.rows[arm]:
                prediction = row["prediction"]
                trace = prediction["circuit_trace"]
                seconds = sum(node["output"]["elapsed_seconds"] for node in trace["nodes"])
                self.assertEqual(trace["cost"]["provider_seconds"], seconds)
                self.assertGreaterEqual(prediction["elapsed_seconds"], seconds)
                self.assertEqual(self.circuit_work(prediction, self.request[arm])["model_calls"], 2)


    def test_synthetic_original_route_contract_replays_without_model_calls(self):
        for arm in ("parent", "candidate"):
            for row in self.rows[arm]:
                self.assertEqual(self.circuit_work(row["prediction"], self.request[arm])["model_calls"], 2)


if __name__ == "__main__":
    unittest.main()

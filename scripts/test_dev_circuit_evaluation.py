"""Check that independently retained evaluation and payment bytes cannot be swapped."""
from pathlib import Path
from copy import deepcopy
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import dev_circuit_evaluation as evaluation


CAPTURE = Path(__file__).resolve().parents[1] / "evidence" / "cell-circuit-funded-evaluation-20261123"


def rehash_admission_statements(capture, change):
    """Change untrusted archive statements without dispatching or signing.

    The original signature bytes remain unchanged, so these synthetic archives
    are structural counterexamples, never valid native transactions.
    """
    import cell_learning_business_economics as economics
    import dev_evaluation_payment as payment

    def load(name):
        return evaluation.read(capture / (name + ".json"))

    def save(name, value):
        (capture / (name + ".json")).write_bytes(evaluation.canonical(value))

    admission, reservation, current, effects, delivery = map(load,
        ("ADMISSION", "RESERVATION", "CURRENT", "SIGNED_EFFECTS", "DELIVERY"))
    change(capture, admission)
    save("ADMISSION", admission)
    request = evaluation.sha((capture / "ADMISSION.json").read_bytes())
    reservation["request"] = request
    reservation["terms"]["request"] = list(bytes.fromhex(request))
    record = current["original_full_contract"]
    record["terms"] = deepcopy(reservation["terms"])
    terms = economics._terms(reservation["terms"], wire=True)
    context = {name: bytes(record[name]).hex() for name in ("network", "parameters")}
    payer = bytes(record["payer"]).hex()
    contract, task = economics._contract_identities(terms, context, payer, record["reservation_nonce"])
    record["contract_digest"] = list(bytes.fromhex(contract))
    reservation["task"] = current["task"] = task
    namespace = payment.NAMESPACES[admission["schema"]]
    reservation["claim"] = current["claim"] = economics._native_hash(namespace + b"-claim", bytes.fromhex(task))
    reservation["operation"] = current["operation"] = economics._native_hash(
        namespace + b"-operation", bytes.fromhex(task), bytes.fromhex(request))
    encoded = b"".join(bytes.fromhex(terms[key]) for key in economics.TERM_DIGESTS)
    encoded += b"".join(terms[key].to_bytes(8, "little") for key in economics.TERM_NUMBERS)
    original = bytes.fromhex(reservation["signed_reservation"])
    reservation["signed_reservation"] = (original[:95] + b"TSC1" + bytes.fromhex(task) + encoded + original[-64:]).hex()
    save("RESERVATION", reservation)
    delivery.update(request=request, task=task,
                    reservation_sha256=evaluation.sha((capture / "RESERVATION.json").read_bytes()))
    save("DELIVERY", delivery)
    output = evaluation.sha((capture / "DELIVERY.json").read_bytes())
    current["output"] = output
    record["delivered_output"] = list(bytes.fromhex(output))
    for key, payload in (
        ("signed_delivery", bytes.fromhex(task + output)),
        ("signed_arbitration", b"TSD1" + bytes.fromhex(task + contract + output + current["target_receipt_commitment"]) + b"\x01"),
    ):
        original = bytes.fromhex(effects[key])
        effects[key] = (original[:95] + payload + original[-64:]).hex()
    save("SIGNED_EFFECTS", effects)
    current["original_delivery_operation"] = economics._native_hash(b"tx-id", bytes.fromhex(effects["signed_delivery"]))
    for key in ("historical_payment", "current_payment"):
        current[key].update(source="task:" + task, subject=output,
                            operation=economics._native_hash(b"tx-id", bytes.fromhex(effects["signed_arbitration"])))
    save("CURRENT", current)


def rehash_cost_statements(capture, change):
    """Rebind synthetic archive hashes, retaining the original invalidated signatures."""
    path = capture / "COST.json"
    cost = evaluation.read(path)
    change(cost)
    path.write_bytes(evaluation.canonical(cost))
    charge = evaluation.sha(path.read_bytes())
    path = capture / "DELIVERY.json"
    delivery = evaluation.read(path)
    delivery["cost_sha256"] = charge
    path.write_bytes(evaluation.canonical(delivery))
    rehash_admission_statements(capture, lambda _capture, _admission: None)
    path = capture / "CURRENT.json"
    current = evaluation.read(path)
    current["declared_costs"]["measurement_receipt"] = charge
    path.write_bytes(evaluation.canonical(current))


class ArchivedCostConsistencyTests(unittest.TestCase):
    """Structural counterexamples only; no model execution or native payment."""

    def capture(self, original=CAPTURE):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        target = Path(temporary.name) / "capture"
        shutil.copytree(original, target, ignore=shutil.ignore_patterns("node", "*.sqlite"))
        return target

    def test_cost_example_count_matches_the_original_admission_in_all_modes(self):
        originals = (CAPTURE, CAPTURE.parent / "cell-released-pair-funded-evaluation-20261123",
                     CAPTURE.parent / "cell-historical-funded-evaluation-20261123")
        for original in originals:
            for count in (0, 5, True, 4.0, "4", 2**64):
                with self.subTest(mode=original.name, count=count):
                    capture = self.capture(original)
                    rehash_cost_statements(capture, lambda cost: cost.update(evaluated_examples=count))
                    with self.assertRaisesRegex(ValueError, "evaluation example counters differ"):
                        evaluation.verify(capture)

    def test_rehashed_circuit_cost_matches_the_original_result(self):
        for field in ("model_calls", "input_tokens", "output_tokens"):
            with self.subTest(field=field):
                capture = self.capture()
                rehash_cost_statements(capture, lambda cost: cost["circuit_work"]["candidate"].update({field: 0}))
                with self.assertRaisesRegex(ValueError, "evaluation Circuit cost differs"):
                    evaluation.verify(capture)

    def test_circuit_cost_retains_exact_integer_types(self):
        capture = self.capture()
        rehash_cost_statements(capture, lambda cost: cost["circuit_work"]["parent"].update(model_calls=4.0))
        with self.assertRaisesRegex(ValueError, "evaluation Circuit cost differs"):
            evaluation.verify(capture)


class CircuitWorkReadbackTests(unittest.TestCase):
    """Recount the original offline trace without executing models or payments."""

    def test_paired_totals_are_recomputed_from_every_cold_node(self):
        admission = evaluation.read(CAPTURE / "ADMISSION.json")
        request = evaluation.read(CAPTURE / "evaluation/REQUEST.json")
        original = evaluation.read(CAPTURE / "evaluation/RESULT.json")
        for arm in ("parent", "candidate"):
            for field in ("model_calls", "input_tokens", "output_tokens"):
                with self.subTest(arm=arm, field=field):
                    result = deepcopy(original)
                    result["measured_circuit_work"][arm][field] = 0
                    with self.assertRaisesRegex(ValueError, "Circuit work differs from cold node records"):
                        evaluation.paired_performance(CAPTURE, admission, request, result)

    def test_recount_includes_intermediate_model_calls_and_relay_tokens(self):
        request = evaluation.read(CAPTURE / "evaluation/REQUEST.json")
        expected = evaluation.read(CAPTURE / "evaluation/RESULT.json")["measured_circuit_work"]
        for arm in ("parent", "candidate"):
            observed = dict(model_calls=0, input_tokens=0, output_tokens=0)
            for index in (0, 1):
                prediction = evaluation.read(CAPTURE / "evaluation" / arm / f"{index:04d}.json")["prediction"]
                work = evaluation.circuit_work_from_rows(prediction, request[arm])
                self.assertGreater(work["input_tokens"], prediction["input_tokens"])
                self.assertGreater(work["output_tokens"], prediction["output_tokens"])
                for key, value in work.items():
                    observed[key] += value
            self.assertEqual(observed, expected[arm])

    def test_node_count_must_match_its_retained_token_array(self):
        request = evaluation.read(CAPTURE / "evaluation/REQUEST.json")
        original = evaluation.read(CAPTURE / "evaluation/parent/0000.json")["prediction"]
        for kind in ("input", "output"):
            for value in (0, True, 1.0, "1"):
                with self.subTest(kind=kind, value=value):
                    prediction = deepcopy(original)
                    prediction["circuit_trace"]["nodes"][0]["output"][kind + "_tokens"] = value
                    with self.assertRaisesRegex(ValueError, "Circuit token count differs"):
                        evaluation.circuit_work_from_rows(prediction, request["parent"])

    def test_row_cost_must_match_its_complete_node_inventory(self):
        request = evaluation.read(CAPTURE / "evaluation/REQUEST.json")
        original = evaluation.read(CAPTURE / "evaluation/parent/0000.json")["prediction"]
        for field in ("model_calls", "input_tokens", "output_tokens"):
            with self.subTest(field=field):
                prediction = deepcopy(original)
                prediction["circuit_trace"]["cost"][field] = 0
                with self.assertRaisesRegex(ValueError, "Circuit row cost differs from node records"):
                    evaluation.circuit_work_from_rows(prediction, request["parent"])
        prediction = deepcopy(original)
        prediction["circuit_trace"]["nodes"].pop()
        with self.assertRaisesRegex(ValueError, "Circuit node inventory differs"):
            evaluation.circuit_work_from_rows(prediction, request["parent"])


class CircuitDataflowReadbackTests(unittest.TestCase):
    """Retained generations must agree with the answer and messages being scored."""

    def setUp(self):
        self.request = evaluation.read(CAPTURE / "evaluation/REQUEST.json")
        self.original = evaluation.read(CAPTURE / "evaluation/parent/0000.json")["prediction"]

    def change_node_output(self, prediction, slot, changes):
        """Keep the outer last-slot summary coherent when forging a cold node."""
        prediction["circuit_trace"]["nodes"][slot]["output"].update(changes)
        if slot == 1:
            prediction.update(changes)

    def test_each_cell_uses_its_frozen_generation_limit(self):
        for slot in (0, 1):
            for limit in (2, True, 1.0):
                with self.subTest(slot=slot, limit=limit):
                    prediction = deepcopy(self.original)
                    self.change_node_output(prediction, slot, {"max_new_tokens": limit})
                    with self.assertRaisesRegex(ValueError, "Circuit generation limit differs"):
                        evaluation.circuit_work_from_rows(prediction, self.request["parent"])

    def test_each_cell_termination_is_derived_from_retained_output_tokens(self):
        changes = ({"finish_reason": "eos_token"}, {"eos_seen": True},
                   {"hit_output_limit": False}, {"eos_seen": 0},
                   {"hit_output_limit": 1}, {"output_ids": [2]})
        for slot in (0, 1):
            for change in changes:
                with self.subTest(slot=slot, change=change):
                    prediction = deepcopy(self.original)
                    self.change_node_output(prediction, slot, change)
                    with self.assertRaisesRegex(ValueError, "Circuit generation termination differs"):
                        evaluation.circuit_work_from_rows(prediction, self.request["parent"])

    def test_eos_at_the_generation_limit_retains_eos_termination(self):
        # Token/termination consistency only; no tokenizer decoding is asserted.
        prediction = deepcopy(self.original)
        self.change_node_output(prediction, 1, {"output_ids": [2], "finish_reason": "eos_token",
            "eos_seen": True, "hit_output_limit": False})
        self.assertEqual(evaluation.circuit_work_from_rows(prediction, self.request["parent"]),
                         {"model_calls": 2, "input_tokens": 6, "output_tokens": 2})

    def test_retained_eos_identifier_has_an_exact_integer_type(self):
        for value in (True, 2.0, -1, "2"):
            with self.subTest(value=value):
                prediction = deepcopy(self.original)
                self.change_node_output(prediction, 0, {"eos_token_id": value})
                with self.assertRaisesRegex(ValueError, "Circuit EOS identity differs"):
                    evaluation.circuit_work_from_rows(prediction, self.request["parent"])

    def test_route_receipt_binds_its_frozen_router_and_executed_graph(self):
        for field, value in (("router_digest", "0" * 64), ("graph_id", "disconnected")):
            with self.subTest(field=field):
                prediction = deepcopy(self.original)
                prediction["circuit_trace"]["route"][field] = value
                with self.assertRaisesRegex(ValueError, "Circuit route identity differs"):
                    evaluation.circuit_work_from_rows(prediction, self.request["parent"])

    def test_outer_answer_and_generation_fields_come_from_the_last_cell(self):
        for field, value in (("answer", "forged answer"), ("output_ids", [99]),
                             ("output_tokens", 0), ("finish_reason", "forged reason"),
                             ("eos_seen", True), ("max_new_tokens", 2)):
            with self.subTest(field=field):
                prediction = deepcopy(self.original)
                prediction[field] = value
                with self.assertRaisesRegex(ValueError, "Circuit final prediction differs"):
                    evaluation.circuit_work_from_rows(prediction, self.request["parent"])

    def test_outer_input_fields_come_from_the_first_cell(self):
        for field, value in (("input_ids", [99]), ("input_ids_sha256", "0" * 64),
                             ("input_tokens", 2), ("input_sha256", "0" * 64),
                             ("rendered_input", "another prompt"),
                             ("rendered_input_sha256", "0" * 64)):
            with self.subTest(field=field):
                prediction = deepcopy(self.original)
                prediction[field] = value
                with self.assertRaisesRegex(ValueError, "Circuit final prediction differs"):
                    evaluation.circuit_work_from_rows(prediction, self.request["parent"])

    def test_relay_must_use_the_first_cells_exact_answer(self):
        prediction = deepcopy(self.original)
        prediction["circuit_trace"]["nodes"][1]["request"]["messages"][-1]["content"] = "substituted"
        with self.assertRaisesRegex(ValueError, "Circuit answer relay differs"):
            evaluation.circuit_work_from_rows(prediction, self.request["parent"])

    def test_disconnected_graph_cannot_keep_an_answer_message(self):
        prediction = deepcopy(self.original)
        prediction["circuit_trace"]["graph"] = self.request["parent"]["router"]["graphs"][1]
        with self.assertRaisesRegex(ValueError, "Circuit answer relay differs"):
            evaluation.circuit_work_from_rows(prediction, self.request["parent"])

    def test_consistent_disconnected_control_has_no_answer_message(self):
        # Structural control only: the independent router check now requires
        # the declared disconnected path to win under this synthetic bundle.
        bundle = deepcopy(self.request["parent"])
        bundle["router"]["weights"][1][-1] = 1.0
        bundle["router_sha256"] = evaluation.digest(bundle["router"])
        prediction = deepcopy(self.original)
        prediction["loaded_model_digest"] = evaluation.digest(bundle)
        trace = prediction["circuit_trace"]
        trace["graph"] = bundle["router"]["graphs"][1]
        trace["route"]["graph_id"] = trace["graph"]["graph_id"]
        trace["route"]["router_digest"] = bundle["router_sha256"]
        trace["route"]["scores"] = [0.0, 1.0]
        first, last = trace["nodes"][0], trace["nodes"][1]
        last["request"] = deepcopy(first["request"])
        for key in ("input_ids", "input_ids_sha256", "input_tokens", "input_sha256",
                    "rendered_input", "rendered_input_sha256"):
            last["output"][key] = deepcopy(first["output"][key])
        trace["cost"]["input_tokens"] = 2 * first["output"]["input_tokens"]
        work = evaluation.circuit_work_from_rows(prediction, bundle)
        self.assertEqual(work, {"model_calls": 2, "input_tokens": 2, "output_tokens": 2})

    def test_relay_must_obey_the_frozen_byte_cap(self):
        prediction = deepcopy(self.original)
        answer = "x" * (self.request["parent"]["budget"]["max_relay_bytes"] + 1)
        nodes = prediction["circuit_trace"]["nodes"]
        nodes[0]["output"]["answer"] = answer
        nodes[1]["request"]["messages"][-1]["content"] = answer
        with self.assertRaisesRegex(ValueError, "Circuit relay byte budget differs"):
            evaluation.circuit_work_from_rows(prediction, self.request["parent"])

    def test_each_node_binds_its_rendered_input_bytes(self):
        prediction = deepcopy(self.original)
        prediction["circuit_trace"]["nodes"][1]["output"]["rendered_input"] = "replaced"
        with self.assertRaisesRegex(ValueError, "Circuit node input identity differs"):
            evaluation.circuit_work_from_rows(prediction, self.request["parent"])

    def replay_changed_row(self, change, *, arms=("parent",)):
        with tempfile.TemporaryDirectory() as raw:
            capture = Path(raw)
            shutil.copytree(CAPTURE, capture, dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns("node", "*.sqlite"))
            result = evaluation.read(capture / "evaluation/RESULT.json")
            for arm in arms:
                directory = capture / "evaluation" / arm
                row = evaluation.read(directory / "0000.json")
                change(row)
                (directory / "0000.json").write_bytes(evaluation.canonical(row))
                receipt = evaluation.read(directory / "END.json")
                receipt["row_hashes"][0] = evaluation.digest(row)
                (directory / "END.json").write_bytes(evaluation.canonical(receipt))
                result["cold_receipts"][("parent", "candidate").index(arm)] = receipt
            return evaluation.paired_performance(capture, evaluation.read(capture / "ADMISSION.json"),
                                                 self.request, result)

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


class CircuitTimingReadbackTests(unittest.TestCase):
    """The archived serial Circuit must obey its original producer's time relation."""

    def setUp(self):
        self.bundle = evaluation.read(CAPTURE / "evaluation/REQUEST.json")["parent"]
        self.prediction = evaluation.read(CAPTURE / "evaluation/parent/0000.json")["prediction"]

    def test_original_four_rows_retain_provider_cost_and_elapsed_bound(self):
        request = evaluation.read(CAPTURE / "evaluation/REQUEST.json")
        for arm in ("parent", "candidate"):
            for index in (0, 1):
                with self.subTest(arm=arm, index=index):
                    prediction = evaluation.read(CAPTURE / "evaluation" / arm / f"{index:04d}.json")["prediction"]
                    trace = prediction["circuit_trace"]
                    seconds = sum(node["output"]["elapsed_seconds"] for node in trace["nodes"])
                    self.assertEqual(trace["cost"]["provider_seconds"], seconds)
                    self.assertGreaterEqual(prediction["elapsed_seconds"], seconds)
                    self.assertEqual(evaluation.circuit_work_from_rows(prediction, request[arm])["model_calls"], 2)

    def test_each_node_refuses_invalid_declared_duration(self):
        for slot in (0, 1):
            for value in (-1.0, True, "0", None, float("inf"), float("nan"), 10**400):
                with self.subTest(slot=slot, value=str(value)):
                    prediction = deepcopy(self.prediction)
                    prediction["circuit_trace"]["nodes"][slot]["output"]["elapsed_seconds"] = value
                    with self.assertRaisesRegex(ValueError, "Circuit node timing differs"):
                        evaluation.circuit_work_from_rows(prediction, self.bundle)

    def test_provider_sum_cannot_be_replaced_while_token_costs_match(self):
        for value in (-1.0, 0.0, 999.0, True, "0", None, float("inf"), float("nan"), 10**400):
            with self.subTest(value=str(value)):
                prediction = deepcopy(self.prediction)
                prediction["circuit_trace"]["cost"]["provider_seconds"] = value
                with self.assertRaisesRegex(ValueError, "Circuit provider timing differs"):
                    evaluation.circuit_work_from_rows(prediction, self.bundle)

    def test_outer_clock_must_cover_the_serial_generations(self):
        seconds = self.prediction["circuit_trace"]["cost"]["provider_seconds"]
        for value in (-1.0, 0.0, seconds / 2, True, "0", None, float("inf"), float("nan"), 10**400):
            with self.subTest(value=str(value)):
                prediction = deepcopy(self.prediction)
                prediction["elapsed_seconds"] = value
                with self.assertRaisesRegex(ValueError, "Circuit elapsed timing differs"):
                    evaluation.circuit_work_from_rows(prediction, self.bundle)

    def test_final_slot_profile_does_not_claim_internal_verifier_calls(self):
        for value in (1, -1, False, 0.0, "0", None):
            with self.subTest(value=value):
                prediction = deepcopy(self.prediction)
                prediction["circuit_trace"]["cost"]["verifier_calls"] = value
                with self.assertRaisesRegex(ValueError, "Circuit verifier count differs"):
                    evaluation.circuit_work_from_rows(prediction, self.bundle)

    def test_finite_individual_clocks_cannot_overflow_the_provider_sum(self):
        prediction = deepcopy(self.prediction)
        for node in prediction["circuit_trace"]["nodes"]:
            node["output"]["elapsed_seconds"] = sys.float_info.max
        prediction["circuit_trace"]["cost"]["provider_seconds"] = sys.float_info.max
        prediction["elapsed_seconds"] = sys.float_info.max
        with self.assertRaisesRegex(ValueError, "Circuit provider timing differs"):
            evaluation.circuit_work_from_rows(prediction, self.bundle)


class FrozenCellModelContractTests(unittest.TestCase):
    """Rebound archived identities cannot override a cell's frozen runtime.

    These are structural counterexamples using the retained engineering trace;
    no altered archive is a signed transaction or a new model execution.
    """

    def case(self, slot, changes):
        request = evaluation.read(CAPTURE / "evaluation/REQUEST.json")
        bundle = request["parent"]
        prediction = evaluation.read(CAPTURE / "evaluation/parent/0000.json")["prediction"]
        node = prediction["circuit_trace"]["nodes"][slot]
        model = bundle["models"][node["cell_id"]]
        for key, value in changes.items():
            if value is ...:
                model["runtime"].pop(key)
            else:
                model["runtime"][key] = value
        node["output"]["loaded_model_digest"] = evaluation.digest(model)
        prediction["loaded_model_digest"] = evaluation.digest(bundle)
        return prediction, bundle

    def test_frozen_input_cap_applies_to_the_relay_cell(self):
        for maximum in (1, 4):
            with self.subTest(maximum=maximum):
                prediction, bundle = self.case(1, {"max_input_tokens": maximum})
                self.assertEqual(prediction["circuit_trace"]["nodes"][1]["output"]["input_tokens"], 5)
                self.assertEqual(bundle["budget"]["max_input_tokens_per_call"], 24)
                with self.assertRaisesRegex(ValueError, "Circuit model token budget differs"):
                    evaluation.circuit_work_from_rows(prediction, bundle)

    def test_frozen_input_caps_are_exact_positive_integers_inside_the_bundle(self):
        for slot in (0, 1):
            for maximum in (False, True, 24.0, 0, -1, 25, ...):
                with self.subTest(slot=slot, maximum=maximum):
                    prediction, bundle = self.case(slot, {"max_input_tokens": maximum})
                    with self.assertRaisesRegex(ValueError, "Circuit model token budget differs"):
                        evaluation.circuit_work_from_rows(prediction, bundle)

    def test_frozen_native_chat_protocol_cannot_be_replaced_or_omitted(self):
        for slot in (0, 1):
            for protocol in ("legacy_v1", None, False, ...):
                with self.subTest(slot=slot, protocol=protocol):
                    prediction, bundle = self.case(slot, {"message_protocol": protocol})
                    with self.assertRaisesRegex(ValueError, "Circuit model message protocol differs"):
                        evaluation.circuit_work_from_rows(prediction, bundle)

    def test_frozen_output_cap_cannot_exceed_the_circuit_budget(self):
        prediction, bundle = self.case(1, {"max_new_tokens": 2})
        changes = dict(max_new_tokens=2, output_ids=[2], eos_seen=True,
                       hit_output_limit=False, finish_reason="eos_token")
        prediction["circuit_trace"]["nodes"][1]["output"].update(changes)
        prediction.update(changes)
        with self.assertRaisesRegex(ValueError, "Circuit model token budget differs"):
            evaluation.circuit_work_from_rows(prediction, bundle)

    def test_each_cell_accepts_its_exact_input_cap(self):
        for slot, maximum in ((0, 1), (1, 5)):
            with self.subTest(slot=slot):
                prediction, bundle = self.case(slot, {"max_input_tokens": maximum})
                self.assertEqual(evaluation.circuit_work_from_rows(prediction, bundle),
                                 {"model_calls": 2, "input_tokens": 6, "output_tokens": 2})

    def test_rehashed_empty_cell_inputs_are_rejected(self):
        for slot in (0, 1):
            with self.subTest(slot=slot):
                prediction, bundle = self.case(slot, {})
                changes = dict(input_tokens=0, input_ids=[],
                               input_ids_sha256=evaluation.digest([]))
                trace = prediction["circuit_trace"]
                trace["nodes"][slot]["output"].update(changes)
                if slot == 0:
                    prediction.update(changes)
                trace["cost"]["input_tokens"] = sum(
                    node["output"]["input_tokens"] for node in trace["nodes"])
                self.assertTrue(trace["nodes"][slot]["output"]["rendered_input"])
                with self.assertRaisesRegex(ValueError, "Circuit token count differs"):
                    evaluation.circuit_work_from_rows(prediction, bundle)

    def test_empty_final_output_remains_within_the_original_contract(self):
        prediction, bundle = self.case(1, {})
        changes = dict(output_tokens=0, output_ids=[], answer="", eos_seen=False,
                       hit_output_limit=False, finish_reason="other")
        trace = prediction["circuit_trace"]
        trace["nodes"][1]["output"].update(changes)
        prediction.update(changes)
        trace["cost"]["output_tokens"] = sum(
            node["output"]["output_tokens"] for node in trace["nodes"])
        self.assertEqual(evaluation.circuit_work_from_rows(prediction, bundle),
                         {"model_calls": 2, "input_tokens": 6, "output_tokens": 1})

    def test_original_paired_archive_keeps_its_scoped_observation(self):
        report = evaluation.paired_performance(CAPTURE,
            evaluation.read(CAPTURE / "ADMISSION.json"),
            evaluation.read(CAPTURE / "evaluation/REQUEST.json"),
            evaluation.read(CAPTURE / "evaluation/RESULT.json"))
        self.assertEqual(report["future_success_count_delta"], 1)
        self.assertTrue(report["old_parent_successes_preserved"])
        self.assertFalse(report["actual_consumer_use_verified"])
        self.assertFalse(report["learning_improvement_bonus"])


class CircuitRouterReadbackTests(unittest.TestCase):
    """A valid graph inventory cannot substitute for the frozen route decision."""

    def setUp(self):
        self.bundle = evaluation.read(CAPTURE / "evaluation/REQUEST.json")["parent"]
        self.prediction = evaluation.read(CAPTURE / "evaluation/parent/0000.json")["prediction"]

    def rebind_router(self):
        self.bundle["router_sha256"] = evaluation.digest(self.bundle["router"])
        self.prediction["loaded_model_digest"] = evaluation.digest(self.bundle)
        self.prediction["circuit_trace"]["route"]["router_digest"] = self.bundle["router_sha256"]

    def disconnect(self):
        trace = self.prediction["circuit_trace"]
        trace["graph"] = self.bundle["router"]["graphs"][1]
        trace["route"]["graph_id"] = trace["graph"]["graph_id"]
        first, last = trace["nodes"]
        last["request"] = deepcopy(first["request"])
        for key in ("input_ids", "input_ids_sha256", "input_tokens", "input_sha256",
                    "rendered_input", "rendered_input_sha256"):
            last["output"][key] = deepcopy(first["output"][key])
        trace["cost"]["input_tokens"] = 2 * first["output"]["input_tokens"]

    def test_original_archive_routes_replay_without_model_calls(self):
        request = evaluation.read(CAPTURE / "evaluation/REQUEST.json")
        for arm in ("parent", "candidate"):
            for index in (0, 1):
                with self.subTest(arm=arm, index=index):
                    prediction = evaluation.read(CAPTURE / "evaluation" / arm / f"{index:04d}.json")["prediction"]
                    self.assertEqual(evaluation.circuit_work_from_rows(prediction, request[arm])["model_calls"], 2)

    def test_retained_features_must_come_from_the_original_prompt(self):
        self.prediction["circuit_trace"]["route"]["features_digest"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "Circuit router features differ"):
            evaluation.circuit_work_from_rows(self.prediction, self.bundle)

    def test_fabricated_scores_cannot_name_a_valid_graph(self):
        self.prediction["circuit_trace"]["route"]["scores"] = [0.125, 0.0]
        with self.assertRaisesRegex(ValueError, "Circuit router score differs"):
            evaluation.circuit_work_from_rows(self.prediction, self.bundle)

    def test_graph_membership_does_not_override_the_router_tie_break(self):
        self.disconnect()
        with self.assertRaisesRegex(ValueError, "Circuit router selection differs"):
            evaluation.circuit_work_from_rows(self.prediction, self.bundle)

    def test_cost_counters_and_scope_are_recomputed(self):
        original = deepcopy(self.prediction)
        for key, value in (("prompt_bytes", 6), ("lexical_hashes", 2), ("score_dot_mac", 33),
                           ("prompt_bytes", 5.0), ("lexical_hashes", True),
                           ("full_operation_count_known", True)):
            with self.subTest(key=key, value=value):
                self.prediction = deepcopy(original)
                self.prediction["circuit_trace"]["route"]["cost"][key] = value
                with self.assertRaisesRegex(ValueError, "Circuit router cost differs"):
                    evaluation.circuit_work_from_rows(self.prediction, self.bundle)

    def test_router_cannot_declare_reference_or_outcome_access(self):
        self.prediction["circuit_trace"]["route"]["reads"] = "reference answer"
        with self.assertRaisesRegex(ValueError, "Circuit router input scope differs"):
            evaluation.circuit_work_from_rows(self.prediction, self.bundle)

    def test_routing_times_are_finite_nonnegative_numbers(self):
        original = deepcopy(self.prediction)
        for key in ("wall_seconds", "cpu_seconds"):
            for value in (-1.0, True, "0"):
                with self.subTest(key=key, value=value):
                    self.prediction = deepcopy(original)
                    self.prediction["circuit_trace"]["route"]["cost"][key] = value
                    with self.assertRaisesRegex(ValueError, "Circuit router timing differs"):
                        evaluation.circuit_work_from_rows(self.prediction, self.bundle)

    def test_refrozen_invalid_numeric_router_is_not_accepted(self):
        original = deepcopy(self.bundle)
        cases = (("width", True), ("width", 17), ("weights", [[0.0] * 17]),
                 ("weights", [[False] * 17, [0.0] * 17]),
                 ("weights", [["0.0"] * 17, [0.0] * 17]))
        for field, value in cases:
            with self.subTest(field=field, value=value):
                self.bundle = deepcopy(original)
                if field == "width":
                    self.bundle["router"]["plan"]["feature_dimensions"] = value
                else:
                    self.bundle["router"]["weights"] = value
                self.rebind_router()
                with self.assertRaisesRegex(ValueError, "Circuit router numeric contract differs"):
                    evaluation.circuit_work_from_rows(self.prediction, self.bundle)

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
            evaluation.circuit_work_from_rows(self.prediction, self.bundle)

    def test_clearly_separated_disconnected_router_is_a_valid_control(self):
        self.bundle["router"]["weights"][1][-1] = 1.0
        self.rebind_router()
        self.disconnect()
        self.prediction["circuit_trace"]["route"]["scores"] = [0.0, 1.0]
        self.assertEqual(evaluation.circuit_work_from_rows(self.prediction, self.bundle),
                         {"model_calls": 2, "input_tokens": 2, "output_tokens": 2})


class ArchivedAdmissionConsistencyTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.capture = Path(temporary.name) / "capture"
        shutil.copytree(CAPTURE, self.capture, ignore=shutil.ignore_patterns("node", "*.sqlite"))

    def change_frozen(self, field, value):
        def change(capture, admission):
            path = capture / "FROZEN.json"
            frozen = evaluation.read(path)
            frozen[field] = value
            path.write_bytes(evaluation.canonical(frozen))
            admission["freeze_file_sha256"] = evaluation.sha(path.read_bytes())
            admission["pins"]["freeze"] = evaluation.digest(frozen)
        rehash_admission_statements(self.capture, change)

    def test_rehashed_retention_cannot_differ_from_original_paired_request(self):
        self.change_frozen("retention", [])
        with self.assertRaisesRegex(ValueError, "frozen evaluation fields changed"):
            evaluation.verify(self.capture)

    def test_rehashed_timeout_cannot_differ_from_original_paired_request(self):
        original = evaluation.read(self.capture / "FROZEN.json")["timeout_seconds"]
        self.change_frozen("timeout_seconds", original + 1)
        with self.assertRaisesRegex(ValueError, "frozen evaluation fields changed"):
            evaluation.verify(self.capture)

    def test_rehashed_float_timeout_cannot_replace_frozen_integer(self):
        original = evaluation.read(self.capture / "FROZEN.json")["timeout_seconds"]
        self.change_frozen("timeout_seconds", float(original))
        with self.assertRaisesRegex(ValueError, "frozen evaluation fields changed"):
            evaluation.verify(self.capture)

    def test_measured_cpu_cannot_exceed_the_rehashed_admission_cap(self):
        rehash_admission_statements(self.capture, lambda capture, admission: admission.update(cpu_limit_ns=1))
        with self.assertRaisesRegex(ValueError, "evaluation CPU cap exceeded or invalid"):
            evaluation.verify(self.capture)

    def test_admission_cpu_cap_is_an_exact_positive_integer(self):
        for value in (False, True, 0, -1, 1e12, "1000000000000", 2**64):
            with self.subTest(value=value):
                rehash_admission_statements(self.capture, lambda capture, admission: admission.update(cpu_limit_ns=value))
                with self.assertRaisesRegex(ValueError, "evaluation CPU cap exceeded or invalid"):
                    evaluation.verify(self.capture)

    def test_exact_cpu_cap_boundary_preserves_structural_scope(self):
        cpu = evaluation.read(self.capture / "COST.json")["cpu_ns"]
        rehash_admission_statements(self.capture, lambda capture, admission: admission.update(cpu_limit_ns=cpu))
        result = evaluation.verify(self.capture)
        self.assertFalse(result["payment_evidence"]["signatures_verified"])
        self.assertFalse(result["payment_evidence"]["native_payment_verified"])
        self.assertFalse(result["paired_performance"]["actual_consumer_use_verified"])


class PairedDenominatorTests(unittest.TestCase):
    """Alter retained rows; these are not newly executed or signed evaluations."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.capture = Path(temporary.name) / "capture"
        shutil.copytree(CAPTURE, self.capture, ignore=shutil.ignore_patterns("node", "*.sqlite"))
        self.admission = evaluation.read(self.capture / "ADMISSION.json")
        self.request = evaluation.read(self.capture / "evaluation/REQUEST.json")
        self.result = evaluation.read(self.capture / "evaluation/RESULT.json")

    def replay(self, *, duplicate_future=False, rename_duplicate=False, repeated_tokens=False):
        """Rehash every row/request statement needed by the original score reader."""
        if duplicate_future:
            extra = deepcopy(self.request["future"][0])
            if rename_duplicate:
                extra["task_id"] += "-renamed"
                extra["record_id"] += "-renamed"
            self.request["future"].append(extra)
            self.result["counts"]["future"]["candidate_only"] = 2
            self.result["future_success_count_delta"] = 2
        tasks = [(panel, task) for panel in ("future", "retention")
                 for task in self.request[panel]]
        request_hash = evaluation.digest(self.request)
        self.admission["pins"]["request"] = request_hash
        self.admission["evaluated_examples"] = 2 * len(tasks)
        self.result["request_sha256"] = request_hash
        receipts = []
        for arm in ("parent", "candidate"):
            directory = self.capture / "evaluation" / arm
            original = [evaluation.read(directory / f"{index:04d}.json") for index in (0, 1)]
            rows = []
            for index, (panel, task) in enumerate(tasks):
                row = deepcopy(original[0 if panel == "future" else 1])
                row.update(task_id=task["task_id"], task_sha256=evaluation.digest(task))
                outcome = row["outcome"]
                outcome["record_id"] = task["record_id"]
                outcome["receipt_sha256"] = evaluation.digest({key: value for key, value in outcome.items()
                    if key not in ("success", "receipt_sha256")})
                if repeated_tokens:
                    row["input_ids_sha256"] = original[0]["input_ids_sha256"]
                (directory / f"{index:04d}.json").write_bytes(evaluation.canonical(row))
                rows.append(row)
            receipt = evaluation.read(directory / "END.json")
            receipt.update(request_sha256=request_hash,
                           row_hashes=[evaluation.digest(row) for row in rows])
            (directory / "END.json").write_bytes(evaluation.canonical(receipt))
            receipts.append(receipt)
        self.result["cold_receipts"] = receipts
        return evaluation.paired_performance(self.capture, self.admission, self.request, self.result)

    def test_copied_future_pair_cannot_inflate_the_gain_denominator(self):
        with self.assertRaisesRegex(ValueError, "repeated task identity"):
            self.replay(duplicate_future=True)

    def test_relabelled_copy_still_repeats_the_effective_input(self):
        with self.assertRaisesRegex(ValueError, "repeated model input token IDs"):
            self.replay(duplicate_future=True, rename_duplicate=True)

    def test_future_and_retention_share_one_task_identity_set(self):
        self.request["retention"][0]["task_id"] = self.request["future"][0]["task_id"]
        with self.assertRaisesRegex(ValueError, "repeated task identity"):
            self.replay()

    def test_future_and_retention_share_one_effective_input_set(self):
        with self.assertRaisesRegex(ValueError, "repeated model input token IDs"):
            self.replay(repeated_tokens=True)


class DevelopmentEvaluationTests(unittest.TestCase):
    def test_retained_evaluation_and_fee(self):
        result = evaluation.verify(CAPTURE)
        self.assertEqual((result["development_units"], result["checked_evaluation_files"]), (2000, 12))

    def test_public_cli_excludes_ledger_material_in_both_modes(self):
        for capture, mode, count in ((CAPTURE, "paired", 12),
                (CAPTURE.parent / "cell-historical-funded-evaluation-20261123", "historical", 4)):
            with self.subTest(mode=mode):
                result = subprocess.run([sys.executable, "-B", evaluation.__file__, "verify", str(capture)],
                                        capture_output=True, text=True, timeout=15, check=True)
                self.assertEqual(result.stderr, "")
                self.assertEqual(json.loads(result.stdout), dict(
                    schema="trnm.development-evaluation-public-summary.v2",
                    status="CONSISTENT_ARCHIVED_STATEMENTS", scope="archived_development_evaluation",
                    evaluation_mode=mode, checked_evaluation_files=count,
                    signed_development_payment_bindings_consistent=True,
                    native_development_fee_verified=False,
                    payment_signatures_verified=False, native_transition_replayed=False,
                    current_branch_membership_authenticated=False, actual_consumer_use_verified=False,
                    learning_improvement_bonus=False, settlement_authorized=False,
                    consensus_credit_authorized=False))
                private = evaluation.verify(capture)
                for key in ("task", "output", "result", "measurement_receipt", "payment_operation", "development_units"):
                    self.assertNotIn(str(private[key]), result.stdout)

    def test_public_summary_does_not_inherit_nested_private_fields(self):
        canary = "private-ledger-canary-not-for-console"
        retained = dict(checked_evaluation_files=12, development_units=canary,
                        payment_operation=canary, extra_private_field=canary,
                        cost_scope={"private": canary}, paired_performance={"private": canary})
        with mock.patch.object(evaluation, "verify", return_value=retained) as original:
            result = evaluation.public_verification_summary(CAPTURE, expected_release="pinned-release")
        original.assert_called_once_with(CAPTURE, expected_release="pinned-release")
        self.assertNotIn(canary, json.dumps(result))
        self.assertEqual(result["checked_evaluation_files"], 12)
        self.assertEqual(retained["development_units"], canary)

    def test_public_cli_still_rejects_a_tampered_fee_before_output(self):
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw)
            shutil.copytree(CAPTURE, path, ignore=shutil.ignore_patterns("node", "*.sqlite"), dirs_exist_ok=True)
            current = evaluation.read(path / "CURRENT.json")
            current["current_payment"]["beneficiary_credit"] += 1
            (path / "CURRENT.json").write_bytes(evaluation.canonical(current))
            result = subprocess.run([sys.executable, "-B", evaluation.__file__, "verify", str(path)],
                                    capture_output=True, text=True, timeout=15)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")
            self.assertIn("native development fee or scope mismatch", result.stderr)

    def test_regrade_original_paid_engineering_pairs(self):
        plain = CAPTURE.parent / "cell-released-pair-funded-evaluation-20261123"
        for job, first, delta in [(CAPTURE, "candidate_only", 1), (plain, "neither", 0)]:
            with self.subTest(job=job.name):
                result = evaluation.verify(job)
                score = result["paired_performance"]
                request = evaluation.read(job / "evaluation/REQUEST.json")
                self.assertEqual(result["development_units"], 2000)
                self.assertEqual(score["candidate_sha256"], evaluation.digest(request["candidate"]))
                self.assertEqual(score["rows"], [
                    {"panel": "future", "task_sha256": evaluation.digest(request["future"][0]),
                     "outcome": first, "answers_regraded": True},
                    {"panel": "retention", "task_sha256": evaluation.digest(request["retention"][0]),
                     "outcome": "both", "answers_regraded": True},
                ])
                self.assertEqual(score["future_success_count_delta"], delta)
                self.assertTrue(score["old_parent_successes_preserved"])
                self.assertFalse(score["actual_consumer_use_verified"])
                self.assertFalse(score["learning_improvement_bonus"])

    def test_retained_no_update_preflight_has_no_paid_score(self):
        path = CAPTURE.parent / "cell-inline-source-preflight-20261123"
        observation = evaluation.read(path / "OBSERVATION.json")
        self.assertEqual(observation["source_qualification"]["outcome"], "NoUpdate")
        self.assertEqual(observation["evaluated_predictions"], 0)
        with self.assertRaises(FileNotFoundError):
            evaluation.verify(path)

    def test_counts_and_delta_must_agree_with_original_rows(self):
        result = evaluation.read(CAPTURE / "evaluation/RESULT.json")
        result["counts"]["future"].update(candidate_only=0, neither=1)
        result["future_success_count_delta"] = 0
        with self.assertRaisesRegex(ValueError, "aggregate differs"):
            evaluation.paired_performance(CAPTURE, evaluation.read(CAPTURE / "ADMISSION.json"),
                                          evaluation.read(CAPTURE / "evaluation/REQUEST.json"), result)

    def test_local_regrade_uses_answer_and_expected_structure(self):
        task = evaluation.read(CAPTURE / "evaluation/REQUEST.json")["future"][0]
        row = evaluation.read(CAPTURE / "evaluation/candidate/0000.json")
        outcome = row["outcome"]
        outcome["success"] = False
        outcome["result"] = {"reason": "structure_mismatch", "success": False}
        outcome["receipt_sha256"] = evaluation.digest({k: v for k, v in outcome.items()
                                                        if k not in ("success", "receipt_sha256")})
        with self.assertRaisesRegex(ValueError, "semantic answer replay differs"):
            evaluation.score_receipt(task, row["prediction"], outcome,
                                     {"data.py": outcome["verifier_source_sha256"]})

    def test_raw_candidate_prediction_cannot_be_replaced_by_parents(self):
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw)
            shutil.copytree(CAPTURE, path, ignore=shutil.ignore_patterns("node", "*.sqlite"), dirs_exist_ok=True)
            shutil.copyfile(path / "evaluation/parent/0000.json", path / "evaluation/candidate/0000.json")
            with self.assertRaisesRegex(ValueError, "raw evaluation bytes"):
                evaluation.verify(path)

    def test_replacing_signed_arbitration_with_delivery_is_refused(self):
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw)
            shutil.copytree(CAPTURE, path, ignore=shutil.ignore_patterns("node", "*.sqlite"), dirs_exist_ok=True)
            target = path / "SIGNED_EFFECTS.json"
            payments = evaluation.read(target)
            payments["signed_arbitration"] = payments["signed_delivery"]
            target.write_bytes(evaluation.canonical(payments))
            with self.assertRaisesRegex(ValueError, "signed operation differs"):
                evaluation.verify(path)


class PairedExecutePublicationTests(unittest.TestCase):
    """Exercise the actual publication boundary with synthetic worker outputs.

    Source policy and metering are explicit fixtures. No model is loaded, no
    process costs are measured, and no native funding or settlement is run.
    The original result validators and all retained task/model rows are real.
    """

    captures = (CAPTURE, CAPTURE.parent / "cell-released-pair-funded-evaluation-20261123")

    def job(self, original):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        job = Path(temporary.name) / "job"
        shutil.copytree(original, job, ignore=shutil.ignore_patterns(
            "node", "*.sqlite", "evaluation", "COST.json", "DELIVERY.json",
            "CURRENT.json", "SIGNED_EFFECTS.json"))
        if not (job / "PAIRED_INPUT.json").exists():
            shutil.copyfile(original / "evaluation/REQUEST.json", job / "PAIRED_INPUT.json")
        return job

    def execute(self, job, original, change=lambda output: None):
        import dev_funded_owned_evaluation as funded

        listing = evaluation.read(job / "SOURCE.json")
        entries = listing["package"] if isinstance(listing, dict) else listing

        def worker(*args):
            output = job / "evaluation"
            shutil.copytree(original / "evaluation", output)
            change(output)
            return 10, 20  # Explicit synthetic counters, never measured costs.

        with mock.patch.object(funded, "validate_policy"), \
             mock.patch.object(evaluation, "source_files", return_value=entries), \
             mock.patch.object(funded, "measure_funded", side_effect=worker) as measured, \
             mock.patch.object(funded, "cost_fields", return_value={}):
            self.worker = measured
            evaluation.execute(job, original)

    def no_publication(self, job):
        self.assertFalse((job / "COST.json").exists())
        self.assertFalse((job / "DELIVERY.json").exists())

    def test_original_circuit_and_plain_rows_reach_publication(self):
        for original in self.captures:
            with self.subTest(mode=original.name):
                job = self.job(original)
                self.execute(job, original)
                self.worker.assert_called_once()
                cost = evaluation.read(job / "COST.json")
                delivery = evaluation.read(job / "DELIVERY.json")
                self.assertEqual((cost["cpu_ns"], cost["wall_ns"]), (10, 20))
                self.assertEqual(delivery["cost_sha256"], evaluation.sha((job / "COST.json").read_bytes()))

    def test_false_aggregate_refuses_before_cost_and_delivery(self):
        def change(output):
            path = output / "RESULT.json"
            result = evaluation.read(path)
            result["future_success_count_delta"] = 999
            path.write_bytes(evaluation.canonical(result))

        for original in self.captures:
            with self.subTest(mode=original.name):
                job = self.job(original)
                with self.assertRaisesRegex(ValueError, "paired aggregate"):
                    self.execute(job, original, change)
                self.no_publication(job)
                self.assertEqual(evaluation.read(job / "evaluation/RESULT.json")["future_success_count_delta"], 999)

    def test_evaluated_request_must_match_the_reserved_request(self):
        def change(output):
            path = output / "REQUEST.json"
            request = evaluation.read(path)
            request["timeout_seconds"] += 1
            path.write_bytes(evaluation.canonical(request))

        for original in self.captures:
            with self.subTest(mode=original.name):
                job = self.job(original)
                with self.assertRaisesRegex(ValueError, "evaluated paired request differs"):
                    self.execute(job, original, change)
                self.no_publication(job)

    def test_rehashed_wrong_prediction_refuses_before_publication(self):
        def change(output):
            row_path, end_path, result_path = (output / path for path in (
                "candidate/0000.json", "candidate/END.json", "RESULT.json"))
            row, end, result = map(evaluation.read, (row_path, end_path, result_path))
            row["prediction"]["answer"] += " altered"
            row_path.write_bytes(evaluation.canonical(row))
            end["row_hashes"][0] = evaluation.digest(row)
            end_path.write_bytes(evaluation.canonical(end))
            result["cold_receipts"][1] = end
            result_path.write_bytes(evaluation.canonical(result))

        for original in self.captures:
            with self.subTest(mode=original.name):
                job = self.job(original)
                with self.assertRaises(ValueError):
                    self.execute(job, original, change)
                self.no_publication(job)

    def test_rehashed_plain_runtime_violation_refuses_before_cost_or_delivery(self):
        def change(output):
            row_path, end_path, result_path = (output / path for path in (
                "candidate/0000.json", "candidate/END.json", "RESULT.json"))
            row, end, result = map(evaluation.read, (row_path, end_path, result_path))
            row["prediction"]["external_effect_executed"] = True
            row_path.write_bytes(evaluation.canonical(row))
            end["row_hashes"][0] = evaluation.digest(row)
            end_path.write_bytes(evaluation.canonical(end))
            result["cold_receipts"][1] = end
            result_path.write_bytes(evaluation.canonical(result))

        original = self.captures[1]
        job = self.job(original)
        with self.assertRaisesRegex(ValueError, "plain prediction scope differs"):
            self.execute(job, original, change)
        self.worker.assert_called_once()
        self.no_publication(job)

    def test_rehashed_cell_input_cap_refuses_before_cost_or_delivery(self):
        # Keep all row/END/request hashes coherent while the relay cell claims
        # five input tokens under a newly frozen four-token per-cell cap.
        # The original signatures are deliberately not replaced: this is the
        # same synthetic publication boundary test, not new authorized work.
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        original = Path(temporary.name) / "source"
        shutil.copytree(CAPTURE, original, ignore=shutil.ignore_patterns("node", "*.sqlite"))

        def save(path, value):
            path.write_bytes(evaluation.canonical(value))

        request = evaluation.read(original / "evaluation/REQUEST.json")
        candidate = request["candidate"]
        candidate["models"]["reader"]["runtime"]["max_input_tokens"] = 4
        request_pin, candidate_pin = evaluation.digest(request), evaluation.digest(candidate)
        save(original / "evaluation/REQUEST.json", request)
        frozen = evaluation.read(original / "FROZEN.json")
        frozen["candidate"] = candidate
        save(original / "FROZEN.json", frozen)
        result = evaluation.read(original / "evaluation/RESULT.json")
        result["request_sha256"] = request_pin
        for arm_index, arm in enumerate(("parent", "candidate")):
            directory = original / "evaluation" / arm
            receipt = evaluation.read(directory / "END.json")
            receipt["request_sha256"] = request_pin
            receipt["model_digest"] = evaluation.digest(request[arm])
            for index in range(len(receipt["row_hashes"])):
                path = directory / f"{index:04d}.json"
                row = evaluation.read(path)
                prediction = row["prediction"]
                prediction["loaded_model_digest"] = receipt["model_digest"]
                for node in prediction["circuit_trace"]["nodes"]:
                    node["output"]["loaded_model_digest"] = evaluation.digest(request[arm]["models"][node["cell_id"]])
                save(path, row)
                receipt["row_hashes"][index] = evaluation.digest(row)
            save(directory / "END.json", receipt)
            result["cold_receipts"][arm_index] = receipt
        save(original / "evaluation/RESULT.json", result)
        admission = evaluation.read(original / "ADMISSION.json")
        admission["pins"].update(freeze=evaluation.digest(frozen), request=request_pin, candidate=candidate_pin)
        admission["freeze_file_sha256"] = evaluation.sha((original / "FROZEN.json").read_bytes())
        admission["request_file_sha256"] = evaluation.sha((original / "evaluation/REQUEST.json").read_bytes())
        save(original / "ADMISSION.json", admission)
        reservation = evaluation.read(original / "RESERVATION.json")
        reservation["request"] = evaluation.sha((original / "ADMISSION.json").read_bytes())
        save(original / "RESERVATION.json", reservation)

        job = self.job(original)
        with self.assertRaisesRegex(ValueError, "Circuit model token budget differs"):
            self.execute(job, original)
        self.worker.assert_called_once()
        self.no_publication(job)
        self.assertTrue((job / "evaluation/RESULT.json").is_file())

    def test_missing_cold_row_refuses_before_publication(self):
        for original in self.captures:
            with self.subTest(mode=original.name):
                job = self.job(original)
                with self.assertRaises(FileNotFoundError):
                    self.execute(job, original, lambda output: (output / "candidate/0000.json").unlink())
                self.no_publication(job)

    def test_existing_publication_is_preserved_and_refused_before_worker(self):
        for name in ("COST.json", "DELIVERY.json"):
            with self.subTest(name=name):
                job = self.job(CAPTURE)
                original = b"retained previous observation\n"
                (job / name).write_bytes(original)
                with self.assertRaisesRegex(ValueError, "evaluation publication exists"):
                    self.execute(job, CAPTURE)
                self.worker.assert_not_called()
                self.assertEqual((job / name).read_bytes(), original)
                self.assertFalse((job / "evaluation").exists())
                other = "DELIVERY.json" if name == "COST.json" else "COST.json"
                self.assertFalse((job / other).exists())


class HistoricalServiceTests(unittest.TestCase):
    capture = CAPTURE.parent / "cell-historical-funded-evaluation-20261123"

    def test_historical_fee_replays_with_zero_future_users(self):
        result = evaluation.verify(self.capture)
        self.assertEqual((result["development_units"], result["checked_evaluation_files"]), (2000, 4))
        self.assertNotIn("paired_performance", result)
        observed = evaluation.read(self.capture / "evaluation/RESULT.json")
        self.assertEqual(observed["future_records"], 0)
        self.assertTrue(observed["arms"]["candidate"]["outcomes"]["historical_training_A"])

    def test_seen_task_cannot_be_relabelled_future(self):
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw)
            shutil.copytree(self.capture, path, ignore=shutil.ignore_patterns("node", "*.sqlite"), dirs_exist_ok=True)
            target = path / "evaluation/RESULT.json"
            history = evaluation.read(target)
            history["future_records"] = 1
            target.write_bytes(evaluation.canonical(history))
            with self.assertRaisesRegex(ValueError, "historical replay scope"):
                evaluation.verify(path)

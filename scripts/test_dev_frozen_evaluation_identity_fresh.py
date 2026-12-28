"""Current Circuit frozen identity relations, using only synthetic local JSON."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import dev_circuit_evaluation as evaluation


class FrozenEvaluationIdentityFreshTests(unittest.TestCase):
    def inputs(self):
        schema = "hepta.frozen-circuit-bundle.v1"
        frozen = dict(schema="hepta.paired-cold.freeze.v1",
                      parent={"schema": schema, "runtime": {"max_new_tokens": 1}},
                      candidate={"schema": schema, "runtime": {"max_new_tokens": 1}},
                      retention=[{"task": {"verifier": {"parameters": {"expected": True}}}}],
                      timeout_seconds=12)
        request = dict(deepcopy(frozen), schema="hepta.paired-cold.request.v1",
                       future=[{"task": "unseen engineering fixture"}])
        return frozen, request

    def retained(self, folder, frozen, request):
        evaluation.record(folder / "FROZEN.json", frozen)
        evaluation.record(folder / "paired.json", request)
        # Independently rehash all three exact inputs, as an attacker can.
        return dict(freeze=evaluation.digest(frozen), request=evaluation.digest(request),
                    candidate=evaluation.digest(request["candidate"]))

    def check(self, folder, pins, owned):
        if owned:
            return evaluation.check_owned_circuit_inputs(
                folder, pins, request_path=folder / "paired.json", frozen_path=folder / "FROZEN.json")
        return evaluation.check_inputs(folder, pins)

    def test_type_equal_frozen_answers_refuse_in_both_epochs(self):
        for owned in (False, True):
            for old, new in ((True, 1), (False, 0), (1, 1.0), (0.0, -0.0)):
                with self.subTest(owned=owned, original=old, changed=new), tempfile.TemporaryDirectory() as d:
                    frozen, request = self.inputs()
                    frozen["retention"][0]["task"]["verifier"]["parameters"]["expected"] = old
                    request["retention"][0]["task"]["verifier"]["parameters"]["expected"] = new
                    self.assertEqual(frozen["retention"], request["retention"])
                    self.assertNotEqual(evaluation.canonical(frozen["retention"]),
                                        evaluation.canonical(request["retention"]))
                    folder = Path(d)
                    pins = self.retained(folder, frozen, request)
                    with self.assertRaisesRegex(ValueError, "frozen evaluation fields changed"):
                        self.check(folder, pins, owned)

    def test_type_equal_model_or_timeout_refuse_in_both_epochs(self):
        for owned in (False, True):
            for field in ("parent", "candidate", "timeout_seconds"):
                with self.subTest(owned=owned, field=field), tempfile.TemporaryDirectory() as d:
                    frozen, request = self.inputs()
                    if field == "timeout_seconds":
                        request[field] = float(request[field])
                    else:
                        request[field]["runtime"]["max_new_tokens"] = True
                    folder = Path(d)
                    pins = self.retained(folder, frozen, request)
                    with self.assertRaisesRegex(ValueError, "frozen evaluation fields changed"):
                        self.check(folder, pins, owned)

    def test_object_key_order_and_exact_float_type_are_preserved(self):
        for owned in (False, True):
            with self.subTest(owned=owned), tempfile.TemporaryDirectory() as d:
                frozen, request = self.inputs()
                request["candidate"] = dict(reversed(list(request["candidate"].items())))
                for value in (frozen, request):
                    value["retention"][0]["task"]["verifier"]["parameters"]["expected"] = -0.0
                folder = Path(d)
                pins = self.retained(folder, frozen, request)
                observed = self.check(folder, pins, owned)
                self.assertEqual(evaluation.canonical(observed), evaluation.canonical(request))

    def test_changed_reference_refuses_before_source_snapshot_or_publication(self):
        for owned in (False, True):
            with self.subTest(owned=owned), tempfile.TemporaryDirectory() as d:
                root = Path(d)
                materials, job, source = root / "materials", root / "job", root / "source"
                for folder in (materials, job, source):
                    folder.mkdir(mode=0o700)
                frozen, request = self.inputs()
                request["retention"][0]["task"]["verifier"]["parameters"]["expected"] = 1
                pins = self.retained(materials, frozen, request)
                prepare = evaluation.prepare_owned_circuit_v3 if owned else evaluation.prepare
                with self.assertRaisesRegex(ValueError, "frozen evaluation fields changed"):
                    prepare(job, materials, source, pins)
                self.assertEqual(list(job.iterdir()), [])

    def test_wrong_parent_or_nonlist_panels_refuse_in_both_epochs(self):
        for owned in (False, True):
            for field in ("parent", "retention", "future"):
                with self.subTest(owned=owned, field=field), tempfile.TemporaryDirectory() as d:
                    folder = Path(d)
                    frozen, request = self.inputs()
                    if field == "parent":
                        for value in (frozen, request):
                            value["parent"]["schema"] = "hepta.experimental-model.v1"
                    elif field == "retention":
                        for value in (frozen, request):
                            value["retention"] = {"fixture": "not a panel list"}
                    else:
                        request["future"] = {"fixture": "not a panel list"}
                    pins = self.retained(folder, frozen, request)
                    with self.assertRaises(ValueError):
                        self.check(folder, pins, owned)

    def test_owned_reader_rehashed_output_preserves_exact_request_type(self):
        # This is a file-relation test, not a native process-cost proof.
        # Stand in for the separately checked resource receipt only; the
        # current reader's actual source, input, result, and hash checks run.
        import dev_funded_owned_evaluation as funded

        for changed in (False, True):
            with self.subTest(changed=changed), tempfile.TemporaryDirectory() as d:
                job = Path(d)
                frozen, request = self.inputs()
                pins = self.retained(job, frozen, request)
                (job / "paired.json").rename(job / "PAIRED_INPUT.json")
                runtime = job / "runtime/cell_experiments"
                runtime.mkdir(parents=True)
                (runtime / "paired_cold.py").write_text("# synthetic source only\n")
                evaluation.record(job / "SOURCE.json", evaluation.source_files(runtime))
                output = job / "evaluation"
                output.mkdir()
                submitted = deepcopy(request)
                if changed:
                    submitted["retention"][0]["task"]["verifier"]["parameters"]["expected"] = 1
                evaluation.record(output / "REQUEST.json", submitted)
                parent = evaluation.digest(request["parent"])
                terms = dict(schema=evaluation.OWNED_CIRCUIT_ADMISSION,
                    output_schema=evaluation.OWNED_CIRCUIT_DELIVERY, pins=pins,
                    parent=parent, evaluated_examples=4)
                admission = evaluation.record(job / "ADMISSION.json", terms)
                reservation = evaluation.record(job / "RESERVATION.json",
                                                {"task": "fixture", "request": admission})
                work = {"fixture": "scope only"}
                result = dict(schema="hepta.paired-cold.result.v1", circuit_loaded=True,
                    external_teacher_calls_by_runner=0, request_sha256=pins["request"],
                    measured_circuit_work=work,
                    cold_receipts=[
                        dict(arm=arm, pid=i, model_digest=model,
                             request_sha256=pins["request"], row_hashes=["a", "b"])
                        for i, (arm, model) in enumerate(
                            (("parent", parent), ("candidate", pins["candidate"])), 1)
                    ])
                result_hash = evaluation.record(output / "RESULT.json", result)
                cost = evaluation.record(job / "COST.json", dict(
                    schema=evaluation.OWNED_CIRCUIT_COST, evaluated_examples=4, cpu_ns=1,
                    wall_ns=1, circuit_work=work, evaluation_attempt_sha256="fixture",
                    cpu_scope="synthetic only", cost_completeness_verified=False))
                evaluation.record(job / "DELIVERY.json", dict(
                    schema=evaluation.OWNED_CIRCUIT_DELIVERY, request=admission,
                    task="fixture", reservation_sha256=reservation, model=pins["candidate"],
                    paired_request=pins["request"], result_sha256=result_hash, cost_sha256=cost,
                    raw_evaluation_files=evaluation.owned_evaluation_files(output)))
                with patch.object(funded, "verify_cost", return_value={"synthetic_fixture": True}):
                    if changed:
                        with self.assertRaisesRegex(ValueError, "evaluation request differs"):
                            evaluation.verify_owned_circuit_v3(job)
                    else:
                        receipt = evaluation.verify_owned_circuit_v3(job)
                        self.assertFalse(receipt["native_payment_verified"])
                        self.assertFalse(receipt["settlement_authorized"])
                        self.assertFalse(receipt["production_activation"])

    def test_nonfinite_nested_values_are_never_canonical_frozen_inputs(self):
        # JSON parsing accepts these literals, but the actual canonical hashing
        # contract refuses them. Never invent a successful admission pin.
        for owned in (False, True):
            for bad in (float("nan"), float("inf"), float("-inf")):
                with self.subTest(owned=owned, bad=bad), tempfile.TemporaryDirectory() as d:
                    folder = Path(d)
                    frozen, request = self.inputs()
                    for value in (frozen, request):
                        value["retention"][0]["task"]["verifier"]["parameters"]["expected"] = bad
                    (folder / "FROZEN.json").write_text(json.dumps(frozen))
                    (folder / "paired.json").write_text(json.dumps(request))
                    with self.assertRaises(ValueError):
                        self.check(folder, {}, owned)


if __name__ == "__main__":
    unittest.main()

"""Frozen evaluation JSON must retain the types used by semantic scoring."""

from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

import dev_circuit_evaluation as evaluation


class FrozenEvaluationIdentityTests(unittest.TestCase):
    def inputs(self, circuit):
        schema = "hepta.frozen-circuit-bundle.v1" if circuit else "hepta.experimental-model.v1"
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
        return dict(freeze=evaluation.digest(frozen), request=evaluation.digest(request),
                    candidate=evaluation.digest(request["candidate"]))

    def test_type_equal_references_cannot_replace_frozen_answers(self):
        for circuit in (False, True):
            for original, changed in ((True, 1), (False, 0), (1, 1.0), (0.0, -0.0)):
                with self.subTest(circuit=circuit, original=original, changed=changed), \
                        tempfile.TemporaryDirectory() as temporary:
                    frozen, request = self.inputs(circuit)
                    frozen["retention"][0]["task"]["verifier"]["parameters"]["expected"] = original
                    request["retention"][0]["task"]["verifier"]["parameters"]["expected"] = changed
                    self.assertEqual(frozen["retention"], request["retention"])
                    self.assertNotEqual(evaluation.canonical(frozen["retention"]),
                                        evaluation.canonical(request["retention"]))
                    folder = Path(temporary)
                    pins = self.retained(folder, frozen, request)
                    with self.assertRaisesRegex(ValueError, "frozen evaluation fields changed"):
                        evaluation.check_inputs(folder, pins, circuit=circuit)

    def test_type_equal_model_or_timeout_changes_are_rejected(self):
        for circuit in (False, True):
            for field in ("parent", "candidate", "timeout_seconds"):
                with self.subTest(circuit=circuit, field=field), tempfile.TemporaryDirectory() as temporary:
                    frozen, request = self.inputs(circuit)
                    if field == "timeout_seconds":
                        request[field] = float(request[field])
                    else:
                        request[field]["runtime"]["max_new_tokens"] = True
                    folder = Path(temporary)
                    pins = self.retained(folder, frozen, request)
                    with self.assertRaisesRegex(ValueError, "frozen evaluation fields changed"):
                        evaluation.check_inputs(folder, pins, circuit=circuit)

    def test_object_key_order_does_not_change_the_frozen_contract(self):
        for circuit in (False, True):
            with self.subTest(circuit=circuit), tempfile.TemporaryDirectory() as temporary:
                frozen, request = self.inputs(circuit)
                request["candidate"] = dict(reversed(list(request["candidate"].items())))
                folder = Path(temporary)
                pins = self.retained(folder, frozen, request)
                self.assertEqual(evaluation.check_inputs(folder, pins, circuit=circuit), request)

    def test_changed_reference_refuses_before_source_snapshot_or_publication(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            materials, job = root / "materials", root / "job"
            materials.mkdir()
            job.mkdir()
            frozen, request = self.inputs(circuit=True)
            request["retention"][0]["task"]["verifier"]["parameters"]["expected"] = 1
            pins = self.retained(materials, frozen, request)
            with self.assertRaisesRegex(ValueError, "frozen evaluation fields changed"):
                evaluation.prepare(job, materials, root / "source-does-not-exist", pins)
            self.assertEqual(list(job.iterdir()), [])


if __name__ == "__main__":
    unittest.main()

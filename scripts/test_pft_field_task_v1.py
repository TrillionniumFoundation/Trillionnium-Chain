"""FieldTask originals, numerical negative controls and independent effect states.

Gaussian integration is an explicit dependency gate, not an optional skipped
success: set PFT_PARAMETER_FIELD_MODULE to the real pinned producer source.
"""
from copy import deepcopy
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import pft_field_task_v1 as field


# Retained original numerical rows from ee05baf402d81619965e53445aac02d212a9b2b1
# scripts/test_pft_raw_statistics_readback.py, blob 501a4cf6a68bac7ba572b4bfaf1d6c6ce33e1c35.
# This is an explicitly synthetic test fixture, not claimed customer data.
ORIGINAL_X = [[1., 0.], [0., 2.], [1., 1.], [2., 1.], [-1., 1.]]
ORIGINAL_Y = [[2., 1.], [4., -1.], [3., 0.], [1., 2.], [-2., 3.]]
ORIGINAL_W = [[13 / 15, 1 / 6], [31 / 30, 1 / 3]]


def fixed(weight):
    return dict(schema=field.FIXED_SCHEMA, family=field.FIXED_FAMILY,
                numeric_profile=field.FIXED_EVAL_PROFILE, weight=weight)


def pairs(x=None, y=None, *, gaussian=False, protected=None):
    x, y = deepcopy((ORIGINAL_X if x is None else x, ORIGINAL_Y if y is None else y))
    result = dict(schema="trnm.pft.paired-readout-data.v1", x=x, y=y, ridge=1.0,
                  source_sha256=field.sha(field.canonical(dict(x=x, y=y))),
                  sample_ids=[field.sha(f"original-synthetic-row-{i}".encode()) for i in range(len(x))])
    if gaussian:
        result.update(fit_time=0.0, fit_policy="weighted-ridge-fixed-basis-with-declared-protection-v1",
                      sample_weights=[1.0] * len(x), protected_x=protected)
    return result


def manifest(kind, family, objects, *, module_digest=None, feedback_digest=None, full=True):
    profile, input_semantics, _outputs, _required, objective = field.CONTRACTS[family, kind]
    if family == field.FIXED_FAMILY:
        original = objects["problem"] if kind == "FieldSolve" else objects["field" if kind == "FieldEvaluate" else "parent"]
        d = len(original["a"] if kind == "FieldSolve" else original["weight"])
        m = len(original["b"][0] if kind == "FieldSolve" else original["weight"][0])
        domain = dict(state_dimension=d, output_dimension=m)
        output = "linear_readout_at_x"
    else:
        original = objects[{"FieldSolve": "problem", "FieldEvaluate": "field", "FieldUpdate": "parent"}[kind]]
        if family == field.FEEDBACK_FAMILY:
            original = original["base_field"]
        domain = dict(state_dimension=len(original["centers"][0]), output_dimension=len(original["readout"][0]),
                      time_interval=[0.0, original["T"]])
        output = "full_u_at_t_x" if full else "semantic_u_at_t_x"
    raw = {key: field.canonical(value) for key, value in objects.items()}
    row_cap, parameter_cap, work_cap = ((field.MAX_GAUSSIAN_ROWS, field.MAX_GAUSSIAN_PARAMETERS,
                                       field.MAX_GAUSSIAN_WORK_TERMS) if family in (field.GAUSSIAN_FAMILY, field.FEEDBACK_FAMILY) else
                                      (field.MAX_ROWS, field.MAX_PARAMETERS, field.MAX_WORK_TERMS))
    value = dict(schema=field.MANIFEST_SCHEMA, protocol_sha256=field.PROTOCOL_SHA256,
                 task_id=field.sha((family + kind).encode()), task_kind=kind,
                 family=family, numeric_profile=profile, input_semantics=input_semantics,
                 output_semantics=output, domain=domain, objective=objective,
                 bindings={key: field.sha(value) for key, value in raw.items()},
                 budget=dict(max_rows=row_cap, max_parameters=parameter_cap, max_work_terms=work_cap))
    if family in (field.GAUSSIAN_FAMILY, field.FEEDBACK_FAMILY):
        value["producer_code_sha256"] = module_digest
    if family == field.FEEDBACK_FAMILY:
        value["feedback_code_sha256"] = feedback_digest
    return value, raw


def bound(value, raw):
    encoded = field.canonical(value)
    return field.validate_task(encoded, field.sha(encoded), raw)


def assert_unearned(test, report):
    test.assertEqual(report["scientific_result"]["status"], "verified-within-declared-scope")
    test.assertEqual(report["model_improvement"]["status"], "not-evaluated")
    test.assertEqual(report["actual_consumer_use"]["status"], "not-observed-by-this-verifier")
    test.assertEqual(report["native_payment"]["status"], "not-observed-by-this-verifier")
    test.assertEqual(report["reference_service_settlement"]["status"], "not-run")
    test.assertEqual(report["additional_consensus_credit"], 0)
    for key in ("source_provenance_authenticated", "producer_execution_authenticated",
                "native_loader_wire_compatible", "current_native_adoption_verified",
                "authorizes_native_adoption", "authorizes_native_payment", "authorizes_consensus_weight"):
        test.assertIs(report[key], False)


class FixedFieldTests(unittest.TestCase):
    def pure_solve(self):
        return manifest("FieldSolve", field.FIXED_FAMILY,
                        {"problem": dict(schema="trnm.pft.spd-quadratic.v1", a=[[8., 2.], [2., 8.]], b=[[9., 2.], [10., 3.]])})

    def test_original_spd_solution_and_wrong_solution_control(self):
        value, raw = self.pure_solve()
        self.assertEqual(set(raw), {"problem"})
        task = bound(value, raw)
        result = field.execute_task(task)
        parsed = field.decode(result)
        for row, expected in zip(parsed["value"]["weight"], ORIGINAL_W):
            for actual, exact in zip(row, expected):
                self.assertAlmostEqual(actual, exact, places=14)
        assert_unearned(self, field.verify_result(task, result))
        parsed["value"]["weight"][0][0] += 0.01
        with self.assertRaisesRegex(ValueError, "SCIENTIFIC_RESIDUAL"):
            field.verify_result(task, field.canonical(parsed))

    def test_frozen_profile_original_bytes(self):
        original = Path(field.__file__).resolve().parents[1] / "config/pon/pft-field-task-profile-v1.json"
        self.assertEqual(original.read_bytes(), field.canonical(field.PROTOCOL))
        self.assertEqual(field.sha(original.read_bytes()), field.PROTOCOL_SHA256)

    def test_original_paired_update_and_parent_regularizer(self):
        value, raw = manifest("FieldUpdate", field.FIXED_FAMILY,
                              {"parent": fixed([[0., 0.], [0., 0.]]), "pairs": pairs()})
        task = bound(value, raw)
        result = field.execute_task(task)
        for row, expected in zip(field.decode(result)["value"]["weight"], ORIGINAL_W):
            for actual, exact in zip(row, expected):
                self.assertAlmostEqual(actual, exact, places=14)
        assert_unearned(self, field.verify_result(task, result))
        value2, raw2 = manifest("FieldUpdate", field.FIXED_FAMILY,
                                {"parent": fixed([[2.]]), "pairs": pairs([[1.]], [[4.]])})
        result2 = field.execute_task(bound(value2, raw2))
        self.assertAlmostEqual(field.decode(result2)["value"]["weight"][0][0], 3.0, places=14)
        changed = field.decode(raw["pairs"])
        changed["y"][0][0] += 1.0
        raw["pairs"] = field.canonical(changed)
        value["bindings"]["pairs"] = field.sha(raw["pairs"])
        new_task = bound(value, raw)
        stale = field.decode(result)
        stale["manifest_sha256"] = new_task.expected_manifest_sha256
        with self.assertRaisesRegex(ValueError, "SCIENTIFIC_RESIDUAL"):
            field.verify_result(new_task, field.canonical(stale))

    def test_exact_sum_evaluation_and_numeric_range(self):
        value, raw = manifest("FieldEvaluate", field.FIXED_FAMILY,
            {"field": fixed([[1.], [1.], [1.]]),
             "query": dict(schema="trnm.pft.fixed-head-query.v1", x=[[1e16, 1., -1e16]])})
        task = bound(value, raw)
        result = field.execute_task(task)
        self.assertEqual(field.decode(result)["value"]["readout"], [[1.0]])
        assert_unearned(self, field.verify_result(task, result))
        for left, right in (([1e308], [2.0]), ([1e-200], [1e-200]), ([5e-324], [1.0])):
            with self.subTest(left=left), self.assertRaises(ValueError):
                field.dot(left, right)

    def test_discriminants_pins_bad_json_and_budget_refuse(self):
        value, raw = self.pure_solve()
        for key, replacement in (("task_kind", "FieldEvaluate"), ("numeric_profile", field.GAUSSIAN_PROFILE),
                                 ("input_semantics", field.GAUSSIAN_INPUT), ("family", "unknown-family")):
            changed = dict(value, **{key: replacement})
            with self.subTest(key=key), self.assertRaises(ValueError):
                bound(changed, raw)
        for bad in (b'{"x":1,"x":2}', b'{"x":NaN}', b'{"x":1e999}', b'{"x":1e-999}'):
            with self.subTest(raw=bad), self.assertRaises(ValueError):
                field.decode(bad)
        changed = deepcopy(value)
        changed["budget"]["max_work_terms"] = 1
        with patch.object(field, "solve_spd") as solver, self.assertRaisesRegex(ValueError, "WORK_BUDGET"):
            bound(changed, raw)
        solver.assert_not_called()
        encoded = field.canonical(value)
        with self.assertRaisesRegex(ValueError, "MANIFEST_PIN"):
            field.validate_task(encoded, "0" * 64, raw)
        changed_raw = dict(raw, problem=raw["problem"] + b" ")
        with self.assertRaisesRegex(ValueError, "PAYLOAD_PIN"):
            bound(value, changed_raw)
        for a in ([[1., 2.], [0., 1.]], [[1., 2.], [2., 1.]]):
            changed_value, changed_raw = manifest("FieldSolve", field.FIXED_FAMILY,
                {"problem": dict(schema="trnm.pft.spd-quadratic.v1", a=a, b=[[1.], [1.]])})
            with self.assertRaises(ValueError):
                field.execute_task(bound(changed_value, changed_raw))

    def test_immutable_inputs_and_science_cannot_mint_effects(self):
        value, raw = self.pure_solve()
        task = bound(value, raw)
        raw["problem"] = b"{}"
        value["task_kind"] = "FieldUpdate"
        first = field.execute_task(task)
        self.assertEqual(first, field.execute_task(task))
        assert_unearned(self, field.verify_result(task, first))
        forged = field.decode(first)
        forged["native_payment"] = {"status": "paid"}
        with self.assertRaisesRegex(ValueError, "FIELDS"):
            field.verify_result(task, field.canonical(forged))

    def test_cli_preserves_original_receipt(self):
        value, raw = self.pure_solve()
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as directory:
            directory = Path(directory)
            (directory / "manifest.json").write_bytes(field.canonical(value))
            (directory / "problem.json").write_bytes(raw["problem"])
            command = [sys.executable, "-B", field.__file__, "execute", str(directory / "manifest.json"),
                       field.sha(field.canonical(value)), "--payload", f"problem={directory / 'problem.json'}",
                       "--result", str(directory / "result.json"), "--receipt", str(directory / "receipt.json")]
            completed = subprocess.run(command, capture_output=True, timeout=20)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            original = (directory / "receipt.json").read_bytes()
            collision = subprocess.run(command, capture_output=True, timeout=20)
            self.assertNotEqual(collision.returncode, 0)
            self.assertEqual((directory / "receipt.json").read_bytes(), original)


class GaussianAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        location = os.environ.get("PFT_PARAMETER_FIELD_MODULE")
        if not location:
            raise RuntimeError("PFT_PARAMETER_FIELD_MODULE must name the real producer; integration has not run")
        cls.module_path = Path(location).resolve()
        cls.module_digest = field.sha(cls.module_path.read_bytes())
        feedback_location = os.environ.get("PFT_FEEDBACK_FIELD_MODULE")
        if not feedback_location:
            raise RuntimeError("PFT_FEEDBACK_FIELD_MODULE must name the real feedback wrapper; integration has not run")
        cls.feedback_path = Path(feedback_location).resolve()
        cls.feedback_digest = field.sha(cls.feedback_path.read_bytes())

    def gaussian(self, single=False):
        return dict(schema=field.GAUSSIAN_SCHEMA, family=field.GAUSSIAN_FAMILY, numeric_profile=field.GAUSSIAN_PROFILE,
                    centers=[[0., 0.]] if single else [[-1., 0.], [0., 1.], [1., 0.]],
                    masses=[7.] if single else [1., 2., 1.],
                    readout=[[3., -1.]] if single else [[0.2, -0.1], [0.3, 0.5], [-0.2, 0.4]],
                    ell2=0.5, sigma=0.75, nu=0.9, T=1.3)

    def build(self, kind, objects, full=True):
        return bound(*manifest(kind, field.GAUSSIAN_FAMILY, objects, module_digest=self.module_digest, full=full))

    def feedback(self, single=False):
        return dict(schema=field.FEEDBACK_SCHEMA, family=field.FEEDBACK_FAMILY, numeric_profile=field.FEEDBACK_PROFILE,
                    base_field=self.gaussian(single), feedback_matrix=[[0.3, -0.2], [0.1, 0.4]])

    def build_feedback(self, kind, objects, full=True):
        return bound(*manifest(kind, field.FEEDBACK_FAMILY, objects, module_digest=self.module_digest,
                               feedback_digest=self.feedback_digest, full=full))

    def test_actual_feedback_solve_evaluate_and_matched_driver(self):
        original = self.feedback(single=True)
        base = original["base_field"]
        query = dict(schema="trnm.pft.gaussian-query.v1", t=0.4, x=[[0.2, -0.1]])
        task = self.build_feedback("FieldSolve", {"problem": original, "query": query})
        result = field.execute_task(task, self.module_path, self.feedback_path)
        parsed = field.decode(result)
        values = parsed["value"]["point_values"]
        width = base["ell2"] + base["sigma"]**2 * (base["T"] - query["t"])
        lam = base["sigma"]**2 / base["nu"]
        force = [1.1, -0.1]
        for i in range(2):
            self.assertAlmostEqual(values["drift"][0][i], -base["nu"] * values["control_u"][0][i] + force[i], places=14)
            self.assertAlmostEqual(values["driver"][0][i], -lam / width * force[i], places=14)
        self.assertEqual(values["driver"][0][2:], [0., 0.])
        with patch("pft_gaussian_adapter_v1.load_gaussian_executor", side_effect=AssertionError("reader called producer")):
            assert_unearned(self, field.verify_result(task, result))
        evaluation = self.build_feedback("FieldEvaluate", {"field": parsed["value"]["field"], "query": query})
        evaluated = field.execute_task(evaluation, self.module_path, self.feedback_path)
        assert_unearned(self, field.verify_result(evaluation, evaluated))
        bad = field.decode(evaluated)
        bad["value"]["driver"][0][0] += 0.1
        with self.assertRaisesRegex(ValueError, "POINT_MISMATCH"):
            field.verify_result(evaluation, field.canonical(bad))

    def test_actual_feedback_update_binds_parent_matrix_and_pair_data(self):
        original = self.feedback()
        query = dict(schema="trnm.pft.gaussian-query.v1", t=0.25, x=[[0.2, -0.3]])
        task = self.build_feedback("FieldUpdate",
            {"parent": original, "pairs": pairs(gaussian=True, protected=[[0., 0.]]), "query": query})
        result = field.execute_task(task, self.module_path, self.feedback_path)
        parsed = field.decode(result)
        assert_unearned(self, field.verify_result(task, result))
        before = field.feedback_scalar_value(original, query, True)
        after = parsed["value"]["point_values"]
        self.assertNotEqual(before["semantic_u"], after["semantic_u"])
        self.assertNotEqual(before["drift"], after["drift"])
        self.assertEqual(before["control_u"], after["control_u"])
        bad = deepcopy(parsed)
        bad["value"]["field"]["feedback_matrix"][0][0] += 0.1
        with self.assertRaisesRegex(ValueError, "FEEDBACK_MATRIX_CHANGED"):
            field.verify_result(task, field.canonical(bad))
        value = field.decode(task.manifest_raw)
        value["feedback_code_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "CODE_PIN"):
            field.execute_task(bound(value, dict(task.payloads)), self.module_path, self.feedback_path)

    def test_actual_solve_evaluate_and_scalar_reader_without_producer(self):
        original = self.gaussian(single=True)
        query = dict(schema="trnm.pft.gaussian-query.v1", t=0.4, x=[[0.2, -0.1], [-0.4, 0.3]])
        task = self.build("FieldSolve", {"problem": original, "query": query})
        result = field.execute_task(task, self.module_path)
        parsed = field.decode(result)
        self.assertEqual(parsed["value"]["point_values"]["semantic_u"], [[3., -1.], [3., -1.]])
        width = original["ell2"] + original["sigma"]**2 * (original["T"] - query["t"])
        lam = original["sigma"]**2 / original["nu"]
        self.assertAlmostEqual(parsed["value"]["point_values"]["control_u"][0][0], lam / width * 0.2, places=14)
        self.assertEqual(parsed["value"]["point_values"]["semantic_z"], [[[0., 0.], [0., 0.]]] * 2)
        with patch("pft_gaussian_adapter_v1.load_gaussian_executor", side_effect=AssertionError("reader called producer")):
            assert_unearned(self, field.verify_result(task, result))
        evaluation = self.build("FieldEvaluate", {"field": parsed["value"]["field"], "query": query}, full=False)
        evaluated = field.execute_task(evaluation, self.module_path)
        self.assertEqual(field.decode(evaluated)["value"], {"semantic_u": [[3., -1.], [3., -1.]]})
        assert_unearned(self, field.verify_result(evaluation, evaluated))
        with self.assertRaisesRegex(ValueError, "MODULE_REQUIRED"):
            field.execute_task(task)

    def test_actual_weighted_update_protection_and_independent_stationarity(self):
        original = self.gaussian()
        training = pairs(gaussian=True, protected=[[0., 0.]])
        training["ridge"] = 0.2
        training["sample_weights"] = [1., 2., 1., 0.5, 3.]
        query = dict(schema="trnm.pft.gaussian-query.v1", t=0.25, x=[[0.2, -0.3], [-0.4, 0.5]])
        task = self.build("FieldUpdate", {"parent": original, "pairs": training, "query": query})
        result = field.execute_task(task, self.module_path)
        parsed = field.decode(result)
        solver = parsed["value"]["solver_report"]
        self.assertEqual(solver["neural_backward_calls"], 0)
        self.assertEqual(solver["gradient_optimizer_steps"], 0)
        self.assertEqual(solver["protected_rank"], 1)
        self.assertGreater(solver["readout_change_l2"], 0.01)
        with patch("pft_gaussian_adapter_v1.load_gaussian_executor", side_effect=AssertionError("reader called producer")):
            report = field.verify_result(task, result)
        assert_unearned(self, report)
        self.assertLess(report["scientific_result"]["metrics"]["independent_projected_stationarity_max_abs"], 1e-12)
        self.assertLess(report["scientific_result"]["metrics"]["independent_protected_semantic_max_abs_change"], 1e-12)
        old_values = field.gaussian_scalar_value(original, query, True)
        new_values = field.gaussian_scalar_value(parsed["value"]["field"], query, True)
        self.assertEqual(old_values["control_u"], new_values["control_u"])
        self.assertEqual(old_values["drift"], new_values["drift"])
        self.assertNotEqual(old_values["semantic_u"], new_values["semantic_u"])
        for change, code in ((lambda x: x["field"]["masses"].__setitem__(0, 2.), "FIXED_BASIS_CHANGED"),
                             (lambda x: x["field"]["readout"][0].__setitem__(0, x["field"]["readout"][0][0] + 0.1), "PROTECTION_FAILED"),
                             (lambda x: x["point_values"]["semantic_u"][0].__setitem__(0, x["point_values"]["semantic_u"][0][0] + 0.1), "POINT_MISMATCH"),
                             (lambda x: x["solver_report"].__setitem__("model_quality_evaluated", True), "SOLVER_CLAIM")):
            bad = deepcopy(parsed)
            change(bad["value"])
            with self.subTest(code=code), self.assertRaisesRegex(ValueError, code):
                field.verify_result(task, field.canonical(bad))
        # A symmetric perturbation preserves the center anchor but is not a ridge optimum.
        bad = deepcopy(parsed)
        bad["value"]["field"]["readout"][0][0] += 0.1
        bad["value"]["field"]["readout"][2][0] -= 0.1
        with self.assertRaisesRegex(ValueError, "STATIONARITY_FAILED"):
            field.verify_result(task, field.canonical(bad))

    def test_profile_parent_pair_and_time_boundaries(self):
        original = self.gaussian()
        query = dict(schema="trnm.pft.gaussian-query.v1", t=0.0, x=[[0., 0.]])
        objects = dict(parent=original, pairs=pairs(gaussian=True), query=query)
        value, raw = manifest("FieldUpdate", field.GAUSSIAN_FAMILY, objects, module_digest=self.module_digest)
        changed = deepcopy(value)
        changed["numeric_profile"] = field.FIXED_EVAL_PROFILE
        with self.assertRaisesRegex(ValueError, "CONTRACT_DISCRIMINANT"):
            bound(changed, raw)
        changed = deepcopy(value)
        changed["bindings"]["parent"] = "f" * 64
        with self.assertRaisesRegex(ValueError, "PAYLOAD_PIN"):
            bound(changed, raw)
        changed = deepcopy(value)
        changed["producer_code_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "CODE_PIN"):
            field.execute_task(bound(changed, raw), self.module_path)
        for mutate in (lambda x: x["query"].__setitem__("t", original["T"] + 1),
                       lambda x: x["parent"].__setitem__("masses", [0., 0., 0.]),
                       lambda x: x["pairs"]["sample_ids"].__setitem__(1, x["pairs"]["sample_ids"][0]),
                       lambda x: x["pairs"]["x"][0].__setitem__(0, True),
                       lambda x: x["pairs"].__setitem__("fit_time", 0.2)):
            bad = deepcopy(objects)
            mutate(bad)
            with self.assertRaises(ValueError):
                self.build("FieldUpdate", bad)
        wide = self.gaussian(single=True)
        wide.update(centers=[[0.] * 32], readout=[[1.] * 32])
        oversized = {"field": wide, "query": dict(schema="trnm.pft.gaussian-query.v1", t=0., x=[[0.] * 32] * 1024)}
        with patch("pft_gaussian_adapter_v1.load_gaussian_executor") as producer:
            with self.assertRaisesRegex(ValueError, "RESULT_BYTE_BUDGET"):
                self.build("FieldEvaluate", oversized)
            producer.assert_not_called()

    def test_full_protection_returns_unchanged_field_without_improvement(self):
        original = self.gaussian()
        training = pairs(gaussian=True, protected=deepcopy(original["centers"]))
        query = dict(schema="trnm.pft.gaussian-query.v1", t=original["T"], x=[[0.25, -0.5]])
        task = self.build("FieldUpdate", {"parent": original, "pairs": training, "query": query})
        result = field.execute_task(task, self.module_path)
        parsed = field.decode(result)
        self.assertEqual(parsed["value"]["field"]["readout"], original["readout"])
        self.assertEqual(parsed["value"]["solver_report"]["free_basis_dimension"], 0)
        self.assertEqual(parsed["value"]["solver_report"]["readout_change_l2"], 0)
        assert_unearned(self, field.verify_result(task, result))

    def test_gaussian_cli_cold_readback_without_loading_producer(self):
        objects = {"problem": self.gaussian(), "query": dict(schema="trnm.pft.gaussian-query.v1", t=0.0, x=[[0., 0.]])}
        value, raw = manifest("FieldSolve", field.GAUSSIAN_FAMILY, objects, module_digest=self.module_digest)
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as directory:
            directory = Path(directory)
            manifest_path = directory / "manifest.json"
            manifest_path.write_bytes(field.canonical(value))
            arguments = [str(manifest_path), field.sha(field.canonical(value))]
            for name, content in raw.items():
                path = directory / (name + ".json")
                path.write_bytes(content)
                arguments += ["--payload", f"{name}={path}"]
            arguments += ["--result", str(directory / "result.json")]
            command = [sys.executable, "-B", field.__file__]
            run = subprocess.run(command + ["execute"] + arguments +
                ["--receipt", str(directory / "execution.json"), "--parameter-field-module", str(self.module_path)],
                capture_output=True, timeout=30)
            self.assertEqual(run.returncode, 0, run.stderr + run.stdout)
            cold = subprocess.run(command + ["verify"] + arguments + ["--receipt", str(directory / "readback.json")],
                                  capture_output=True, timeout=20)
            self.assertEqual(cold.returncode, 0, cold.stderr + cold.stdout)
            self.assertEqual((directory / "execution.json").read_bytes(), (directory / "readback.json").read_bytes())


if __name__ == "__main__":
    unittest.main()

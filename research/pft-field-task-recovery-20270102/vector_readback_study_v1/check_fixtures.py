"""Small declared mathematical fixtures; no producer, real dataset, or benchmark.

The scalar oracle is imported only by this separate comparison driver.
"""

from copy import deepcopy
import math
import unittest

import pft_field_contract_v1 as contract
import pft_field_task_v1 as scalar
from pft_gaussian_scalar_v1 import feedback_scalar_value, gaussian_scalar_value
from vector_readback_v1 import RESEARCH_SCHEMA, verify_result_vector


def base(two=False):
    return dict(schema=contract.GAUSSIAN_SCHEMA, family=contract.GAUSSIAN_FAMILY,
        numeric_profile=contract.GAUSSIAN_PROFILE, centers=[[-1.], [1.]] if two else [[0.]],
        masses=[1., 1.] if two else [2.], readout=[[0.], [0.]] if two else [[2.]],
        ell2=1., sigma=1., nu=1., T=1.)


def wrapper(field):
    return dict(schema=contract.FEEDBACK_SCHEMA, family=contract.FEEDBACK_FAMILY,
        numeric_profile=contract.FEEDBACK_PROFILE, base_field=field, feedback_matrix=[[0.25]])


def bound(kind, original, pairs=None, full=True):
    family = original["family"]
    source = original["base_field"] if family == contract.FEEDBACK_FAMILY else original
    profile, input_semantics, _outputs, _required, objective = contract.CONTRACTS[family, kind]
    name = {"FieldEvaluate": "field", "FieldSolve": "problem", "FieldUpdate": "parent"}[kind]
    d, m = len(source["centers"][0]), len(source["readout"][0])
    objects = {name: original, "query": dict(schema="trnm.pft.gaussian-query.v1", t=0.,
        x=[[-1.] * d, [0.] * d, [float(1 + i) for i in range(d)]])}
    if pairs is not None:
        objects["pairs"] = pairs
    raw = {key: contract.canonical(value) for key, value in objects.items()}
    manifest = dict(schema=contract.MANIFEST_SCHEMA, protocol_sha256=contract.PROTOCOL_SHA256,
        task_id=contract.sha((kind + family).encode()), task_kind=kind, family=family,
        numeric_profile=profile, input_semantics=input_semantics,
        output_semantics="full_u_at_t_x" if full else "semantic_u_at_t_x", objective=objective,
        producer_code_sha256="0" * 64,
        domain=dict(state_dimension=d, output_dimension=m, time_interval=[0., source["T"]]),
        bindings={key: contract.sha(value) for key, value in raw.items()},
        budget=dict(max_rows=1024, max_parameters=32768, max_work_terms=64000000))
    if family == contract.FEEDBACK_FAMILY:
        manifest["feedback_code_sha256"] = "1" * 64
    encoded = contract.canonical(manifest)
    return contract.validate_task(encoded, contract.sha(encoded), raw)


def result(task, candidate=None, report=None):
    manifest, payloads = contract.unpack(task)
    feedback = manifest["family"] == contract.FEEDBACK_FAMILY
    original = payloads[{"FieldEvaluate": "field", "FieldSolve": "problem", "FieldUpdate": "parent"}[manifest["task_kind"]]]
    candidate = original if candidate is None else candidate
    reader = feedback_scalar_value if feedback else gaussian_scalar_value
    points = reader(candidate, payloads["query"], manifest["output_semantics"] == "full_u_at_t_x")
    if manifest["task_kind"] == "FieldEvaluate":
        value = points
    else:
        if manifest["task_kind"] == "FieldSolve":
            solver = "registered-analytic-feedback-field-constructor-v1" if feedback else "registered-analytic-field-constructor-v1"
            report = dict(solver=solver, neural_backward_calls=0, gradient_optimizer_steps=0, model_quality_evaluated=False)
        value = dict(field=candidate, solver_report=report, point_values=points)
    return contract.canonical(dict(schema=contract.RESULT_SCHEMA, manifest_sha256=task.expected_manifest_sha256,
        task_kind=manifest["task_kind"], family=manifest["family"], value=value))


def pairs(protected=False):
    return dict(schema="trnm.pft.paired-readout-data.v1", source_sha256="2" * 64,
        sample_ids=[contract.sha(b"mathematical-row-0"), contract.sha(b"mathematical-row-1")],
        x=[[-1.], [1.]], y=[[0.], [2.]] if protected else [[4.], [8.]],
        ridge=0.25 if protected else 0.5, fit_time=0.,
        fit_policy="weighted-ridge-fixed-basis-with-declared-protection-v1",
        sample_weights=None if protected else [1., 3.], protected_x=[[0.]] if protected else None)


def solved(protected=False, feedback=False):
    original, data = base(protected), pairs(protected)
    candidate = deepcopy(original)
    if protected:
        q = math.tanh(0.5)
        a = q / (q * q + 2 * data["ridge"])
        candidate["readout"] = [[-a], [a]]
        data_loss = 0.25 * ((a*q)**2 + (a*q-2)**2)
        change_l2, rank, k = math.sqrt(2) * a, 1, 2
    else:
        b = (7. + 0.5 * 2.) / 1.5
        candidate["readout"] = [[b]]
        data_loss = 0.5 * (0.25 * (b-4.)**2 + 0.75 * (b-8.)**2)
        change_l2, rank, k = abs(b-2.), 0, 1
    report = dict(solver="weighted-ridge-svd-in-protection-nullspace-v1",
        training_rows=2, basis_count=k, outputs=1, ridge=data["ridge"], protected_rank=rank,
        protection_rank_tolerance=1e-12, free_basis_dimension=k-rank, reduced_stationarity_l2=0.,
        protected_semantic_max_abs_change=0., weighted_data_half_mse=data_loss,
        readout_change_l2=change_l2, regularized_objective=data_loss + 0.5*data["ridge"]*change_l2**2,
        neural_backward_calls=0, gradient_optimizer_steps=0, model_quality_evaluated=False)
    if feedback:
        original, candidate = wrapper(original), wrapper(candidate)
    return bound("FieldUpdate", original, data), candidate, report


class VectorReadbackFixtures(unittest.TestCase):
    def both_accept(self, task, raw):
        existing = scalar.verify_result(task, raw)
        research = verify_result_vector(task, raw)
        self.assertEqual(existing["scientific_result"]["status"], "verified-within-declared-scope")
        self.assertEqual(research["schema"], RESEARCH_SCHEMA)
        self.assertEqual(research["scientific_result"]["status"], "verified-within-research-scope")
        self.assertTrue(research["research_only"])
        self.assertEqual(research["additional_consensus_credit"], 0)
        self.assertEqual(research["model_improvement"]["status"], "not-evaluated")
        self.assertEqual(research["actual_consumer_use"]["status"], "not-observed-by-this-verifier")
        self.assertEqual(research["native_payment"]["status"], "not-observed-by-this-verifier")
        self.assertEqual(research["reference_service_settlement"]["status"], "not-run")
        for name in ("authorizes_hia", "authorizes_native_adoption", "authorizes_native_payment",
                     "authorizes_consensus_weight", "production_activation", "frozen_scalar_profile_replaced"):
            self.assertIs(research[name], False)
        return research

    def both_refuse(self, task, raw, error):
        for reader in (scalar.verify_result, verify_result_vector):
            with self.subTest(reader=reader.__name__), self.assertRaisesRegex(ValueError, error):
                reader(task, raw)

    def test_base_and_feedback_evaluate_and_solve_full_and_semantic(self):
        field = base(True)
        field["readout"] = [[-1.5], [2.]]
        for original in (field, wrapper(field)):
            for kind in ("FieldSolve", "FieldEvaluate"):
                for full in (True, False):
                    with self.subTest(family=original["family"], kind=kind, full=full):
                        task = bound(kind, original, full=full)
                        self.both_accept(task, result(task))

    def test_zero_mass_and_terminal_point(self):
        field = base(True)
        field["masses"] = [0., 8.]
        field["readout"] = [[-12.], [3.]]
        task = bound("FieldEvaluate", field)
        manifest, payloads = contract.unpack(task)
        payloads["query"]["t"] = field["T"]
        raw_payloads = {key: contract.canonical(value) for key, value in payloads.items()}
        manifest["bindings"] = {key: contract.sha(value) for key, value in raw_payloads.items()}
        raw_manifest = contract.canonical(manifest)
        task = contract.validate_task(raw_manifest, contract.sha(raw_manifest), raw_payloads)
        self.both_accept(task, result(task))

    def test_non_square_semantic_cross_and_feedback(self):
        field = base()
        field.update(centers=[[-1., 0.5], [1., -2.], [3., 4.]], masses=[2., 3., 0.],
            readout=[[-1., 2., 3.], [4., -2., 0.5], [0., 0., 1.]], ell2=0.7,
            sigma=1.2, nu=0.9, T=1.3)
        feedback = wrapper(field)
        feedback["feedback_matrix"] = [[0.2, -0.3, 0.4], [-0.1, 0.5, 0.1]]
        for original in (field, feedback):
            with self.subTest(family=original["family"]):
                task = bound("FieldEvaluate", original)
                self.both_accept(task, result(task))

    def test_weighted_mean_ridge_and_nonstationary_candidate(self):
        task, candidate, report = solved()
        accepted = self.both_accept(task, result(task, candidate, report))
        self.assertEqual(accepted["execution_accounting"]["svd_calls"], 0)
        candidate["readout"][0][0] += 0.1
        self.both_refuse(task, result(task, candidate, report), "STATIONARITY_FAILED")

    def test_protection_projection_and_broken_anchor(self):
        task, candidate, report = solved(protected=True)
        accepted = self.both_accept(task, result(task, candidate, report))
        self.assertEqual(accepted["execution_accounting"]["svd_calls"], 1)
        self.assertEqual(accepted["scientific_result"]["metrics"]["independent_protection_rank"], 1)
        candidate["readout"][0][0] += 0.1
        self.both_refuse(task, result(task, candidate, report), "PROTECTION_FAILED")

    def test_changed_feedback_and_basis_binding(self):
        task, candidate, report = solved(feedback=True)
        self.both_accept(task, result(task, candidate, report))
        candidate["feedback_matrix"][0][0] += 0.1
        self.both_refuse(task, result(task, candidate, report), "FEEDBACK_MATRIX_CHANGED")
        task, candidate, report = solved()
        candidate["centers"][0][0] += 0.1
        self.both_refuse(task, result(task, candidate, report), "FIXED_BASIS_CHANGED")

    def test_wrong_point_and_unearned_effect_rejected(self):
        task = bound("FieldEvaluate", wrapper(base()))
        encoded = result(task)
        wrong = contract.decode(encoded)
        wrong["value"]["driver"][0][0] += 0.01
        self.both_refuse(task, contract.canonical(wrong), "POINT_MISMATCH")
        forged = contract.decode(encoded)
        forged["native_payment"] = {"status": "paid"}
        self.both_refuse(task, contract.canonical(forged), "FIELDS")


if __name__ == "__main__":
    unittest.main(verbosity=2)

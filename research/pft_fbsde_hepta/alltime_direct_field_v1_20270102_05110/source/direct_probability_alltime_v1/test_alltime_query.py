"""Fixed hand-derived Y/Z goldens, original-result joins and refusal boundaries."""
import copy
import hashlib
import json
import unittest
from fractions import Fraction as F
from common_dyadic_heat_v1.heat_independent_budget import OracleBudget, OracleRefusal
from .alltime_api import query_alltime_field_bytes
from .alltime_fixtures import (
    load_case, read_fixture_bytes, query_object, canonical, fraction, save_query_pair,
)


def ask(context, moment, point, coupling=None, query_id="fixed-alltime"):
    request = canonical(query_object(context, moment, point, coupling, query_id))
    result = query_alltime_field_bytes(context, request)
    return json.loads(result["result_bytes"]), result, request


def scalar_box(box):
    return fraction(box["lower"]), fraction(box["upper"])


class AllTimeFieldTests(unittest.TestCase):
    def assertExactBox(self, box, value):
        self.assertEqual(scalar_box(box), (value, value))

    def test_01_one_state_all_time_nonzero_control_Z(self):
        c, loaded, _ = load_case("three-class-tie")
        self.assertTrue(loaded["prepared"])
        identity = (c.candidate_bytes, c.physics, c.states, c.scale)
        probability = F(435, 1024)
        for moment, width in ((F(0), F(2)), (F(1, 2), F(3, 2)), (F(1), F(1))):
            value, _, _ = ask(c, moment, (F(3),), ((F(1), F(0), F(0)),))
            self.assertExactBox(value["control"]["ideal_enclosures"][0], F(3) / width)
            self.assertExactBox(value["Z"]["ideal_control_enclosures"][0][0], F(1) / width)
            for row in value["Z"]["ideal_semantic_enclosures"]:
                self.assertExactBox(row[0], F(0))
            system = value["coupled_system"]
            self.assertExactBox(system["ideal_H_semantic_enclosures"][0], probability)
            self.assertExactBox(system["ideal_forward_drift_enclosures"][0], -F(3) / width + probability)
            self.assertExactBox(system["ideal_backward_driver_enclosures"][0], -probability / width)
            for box in system["ideal_backward_driver_enclosures"][1:]:
                self.assertExactBox(box, F(0))
        self.assertEqual(identity, (c.candidate_bytes, c.physics, c.states, c.scale))

    def test_02_moving_midpoint_exact_covariance(self):
        c, _, _ = load_case("tight-two-hard")
        delta = F(24573, 32768)
        triples = ((F(0), F(1, 2), F(2), -F(511, 2)),
                   (F(1, 2), F(67, 8), F(3, 2), -F(4090, 9)),
                   (F(1), F(65, 4), F(1), -F(1023)))
        for moment, point, width, control_z in triples:
            value, _, _ = ask(c, moment, (point,), ((F(1), F(-1)),))
            self.assertEqual(fraction(value["kernel"]["gate_row_l1_error_upper"]), F(0))
            self.assertEqual(value["argmax"]["status"], "proved_tie")
            self.assertExactBox(value["control"]["ideal_enclosures"][0], -F(63, 4))
            self.assertExactBox(value["Z"]["ideal_control_enclosures"][0][0], control_z)
            self.assertExactBox(value["Z"]["ideal_semantic_enclosures"][0][0], -16 * delta / width)
            self.assertExactBox(value["Z"]["ideal_semantic_enclosures"][1][0], 16 * delta / width)
            self.assertExactBox(value["coupled_system"]["ideal_forward_drift_enclosures"][0], F(63, 4))
            for box in value["coupled_system"]["ideal_backward_driver_enclosures"]:
                self.assertExactBox(box, F(0))

    def test_03_time_zero_matches_saved_original_results(self):
        c, _, _ = load_case("tight-two-hard")
        for label, point in (("midpoint", F(1, 2)), ("quarter", F(1, 4)), ("right", F(2))):
            raw, _ = read_fixture_bytes(label + ".query-result.json")
            original = json.loads(raw)
            value, report, _ = ask(c, F(0), (point,))
            for key in ("semantic", "kernel", "argmax"):
                self.assertEqual(value[key], original[key])
            self.assertEqual(value["candidate_sha256"], original["candidate_sha256"])
            self.assertFalse(report["execution"]["load_repeated"])
            self.assertFalse(report["execution"]["load_cost_included_in_query_totals"])
            self.assertFalse(value["scope"]["time_integration_used"])

    def test_04_asymmetric_nonzero_time_independent_bernoulli_bounds(self):
        c, _, _ = load_case("tight-two-hard")
        old_raw, _ = read_fixture_bytes("quarter.query-result.json")
        old_quarter = json.loads(old_raw)
        delta = F(24573, 32768)
        for moment, point, width in ((F(1, 2), F(131, 16), F(3, 2)),
                                    (F(1), F(65, 2), F(1))):
            value, _, _ = ask(c, moment, (point,), ((F(1), F(-2)),))
            gate = value["kernel"]
            self.assertGreater(fraction(gate["gate_row_l1_error_upper"]), 0)
            pl, pu = scalar_box(gate["ideal_gate_enclosures"][1])
            vals = (pl * (1 - pl), pu * (1 - pu))
            variance_lo = min(vals)
            variance_hi = F(1, 4) if pl <= F(1, 2) <= pu else max(vals)
            independent_control = ((point - 64 * pu) / width, (point - 64 * pl) / width)
            independent_z = (1 / width - 4096 * variance_hi / width**2,
                             1 / width - 4096 * variance_lo / width**2)
            independent_semantic_z = (-64 * delta * variance_hi / width,
                                     -64 * delta * variance_lo / width)
            for box, reference in (
                    (value["control"]["ideal_enclosures"][0], independent_control),
                    (value["Z"]["ideal_control_enclosures"][0][0], independent_z),
                    (value["Z"]["ideal_semantic_enclosures"][0][0], independent_semantic_z)):
                lo, hi = scalar_box(box)
                self.assertLessEqual(lo, reference[0])
                self.assertGreaterEqual(hi, reference[1])
            if moment == F(1, 2):
                self.assertEqual(tuple(fraction(x) for x in gate["shifted_arguments"]), (F(0), F(8)))
                self.assertEqual(value["semantic"], old_quarter["semantic"])
                self.assertEqual(gate["exp_branches"], {"zero_anchor": 1, "finite_taylor": 1, "proved_tail": 0})
            else:
                self.assertEqual(gate["exp_branches"], {"zero_anchor": 1, "finite_taylor": 0, "proved_tail": 1})
                self.assertEqual(value["argmax"]["unique_index"], 1)

    def test_05_two_dimensions_signed_coupling_rational_physics(self):
        c, _, _ = load_case("one-state-d2")
        value, _, _ = ask(c, F(3, 2), (F(0), F(0)), ((F(1), F(-2), F(3)),
                                                                        (F(-1), F(4), F(-2))))
        self.assertEqual(fraction(value["geometry"]["w0"]), F(29, 8))
        self.assertEqual(fraction(value["geometry"]["w"]), F(1, 4))
        for box, exact in zip(value["control"]["ideal_enclosures"], (-F(261, 8), F(261, 4))):
            self.assertExactBox(box, exact)
        for k, row in enumerate(value["Z"]["ideal_control_enclosures"]):
            for l, box in enumerate(row):
                self.assertExactBox(box, F(27, 4) if k == l else F(0))
        for row in value["Z"]["ideal_semantic_enclosures"]:
            for box in row: self.assertExactBox(box, F(0))
        system = value["coupled_system"]
        for box, exact in zip(system["ideal_H_semantic_enclosures"], (F(27, 1024), F(997, 1024))):
            self.assertExactBox(box, exact)
        for box, exact in zip(system["ideal_forward_drift_enclosures"], (F(66843, 1024), -F(132635, 1024))):
            self.assertExactBox(box, exact)
        for box, exact in zip(system["ideal_backward_driver_enclosures"],
                              (-F(243, 2048), -F(8973, 2048), F(0), F(0), F(0))):
            self.assertExactBox(box, exact)
        self.assertEqual(system["bsde_sign_convention"], "dY=-f_H*dt+Z*dW")

    def test_06_closed_time_identity_and_coupling_refusals(self):
        c, _, _ = load_case("three-class-tie")
        base = query_object(c)
        mutations = [
            lambda o: o.update(t={"n": "-1", "d": "1"}),
            lambda o: o.update(t={"n": "2", "d": "1"}),
            lambda o: o.update(t=0.0),
            lambda o: o.update(t={"n": "1", "d": "0"}),
            lambda o: o.update(x=[]),
            lambda o: o.update(coupling=[]),
            lambda o: o.update(coupling=[[{"n": "0", "d": "1"}]]),
            lambda o: o.pop("coupling"),
            lambda o: o.update(candidate_sha256="0" * 64),
            lambda o: o.update(encoder_sha256="0" * 64),
            lambda o: o.update(numeric_profile="exact-rational-shifted-exp-lr-query-v1"),
            lambda o: o.update(accepted=True),
            lambda o: o["precision"].update(exp_bits=129),
            lambda o: o["precision"].update(gate_bits=True),
            lambda o: o["limits"].update(input_bits=7),
            lambda o: o.update(t={"n": "00", "d": "1"}),
            lambda o: o["precision"].update(fast=True),
        ]
        for mutate in mutations:
            obj = copy.deepcopy(base); mutate(obj)
            with self.assertRaises(OracleRefusal) as caught:
                query_alltime_field_bytes(c, canonical(obj))
            self.assertFalse(caught.exception.alltime_fields_completed_before_raise)
            self.assertGreater(caught.exception.alltime_codec_accounting_at_raise["attempted"], 0)
        duplicate = canonical(base)[:-1] + b',"t":{"n":"0","d":"1"}}'
        with self.assertRaises(OracleRefusal):
            query_alltime_field_bytes(c, duplicate)
        with self.assertRaises(UnicodeDecodeError) as caught:
            query_alltime_field_bytes(c, b"\xff")
        self.assertEqual(caught.exception.alltime_query_stage, "alltime_query_decode")
        self.assertIsNone(caught.exception.alltime_numeric_accounting_at_raise)
        with self.assertRaises(OracleRefusal):
            query_alltime_field_bytes(None, canonical(base))

    def test_07_numeric_budget_and_nonbudget_refusals(self):
        c, _, _ = load_case("tight-two-hard")
        raw = canonical(query_object(c, F(0), (F(1, 4),)))
        tiny = OracleBudget(65536, 1)
        with self.assertRaises(OracleRefusal) as caught:
            query_alltime_field_bytes(c, raw, budget=tiny)
        self.assertEqual(tiny.admitted, 1)
        self.assertGreater(tiny.refused, 0)
        self.assertFalse(caught.exception.alltime_fields_completed_before_raise)
        narrow = query_object(c, F(0), (F(1, 4),))
        narrow["limits"]["temporary_bits"] = 512
        with self.assertRaises(OracleRefusal) as caught:
            query_alltime_field_bytes(c, canonical(narrow))
        self.assertEqual(caught.exception.alltime_query_stage, "alltime_geometry_and_gate")
        self.assertGreater(caught.exception.alltime_numeric_accounting_at_raise["admitted"], 0)
        with self.assertRaises(OracleRefusal) as caught:
            query_alltime_field_bytes(c, raw, budget=object())
        self.assertIsNone(caught.exception.alltime_numeric_accounting_at_raise)
        over_cap = OracleBudget(65536, 2000000)
        with self.assertRaises(OracleRefusal) as caught:
            query_alltime_field_bytes(c, canonical(narrow), budget=over_cap)
        self.assertGreater(over_cap.refused, 0)
        self.assertFalse(caught.exception.alltime_fields_completed_before_raise)

    def test_08_late_output_refusal_retains_completed_fields(self):
        c, _, _ = load_case("three-class-tie")
        obj = query_object(c, F(1), (F(3),))
        obj["limits"]["document_bytes"] = 1024
        raw = canonical(obj)
        self.assertLessEqual(len(raw), 1024)
        with self.assertRaises(OracleRefusal) as caught:
            query_alltime_field_bytes(c, raw)
        error = caught.exception
        self.assertEqual(error.alltime_query_stage, "alltime_result_serialization")
        self.assertTrue(error.alltime_fields_completed_before_raise)
        self.assertTrue(error.alltime_coupling_completed_before_raise)
        self.assertGreater(error.alltime_numeric_accounting_at_raise["admitted"], 0)
        self.assertGreater(error.alltime_numeric_accounting_at_raise["refused"], 0)

    def test_09_actual_saved_alltime_Y_Z_consumption(self):
        result = run_actual_saved_queries()
        self.assertEqual(result["context_count"], 2)
        self.assertEqual(result["query_count"], 3)
        self.assertFalse(result["producer_called"])
        self.assertEqual([row["label"] for row in result["queries"]],
                         ["terminal-midpoint", "half-time-asymmetric", "terminal-d2"])
        for row in result["queries"]:
            value = json.loads(row["actual_result_bytes"])
            self.assertEqual(value["query_sha256"], hashlib.sha256(row["actual_query_bytes"]).hexdigest())
            self.assertEqual(value["candidate_sha256"], row["candidate_sha256"])
            self.assertEqual(row["execution"]["result_sha256"], row["io"][1]["sha256"])
            self.assertFalse(value["scope"]["full_fbsde_trajectory_computed"])
            self.assertFalse(value["Z"]["derivative_of_rounded_query_program"])


def run_actual_saved_queries():
    two, load_two, reads_two = load_case("tight-two-hard")
    d2, load_d2, reads_d2 = load_case("one-state-d2")
    cases = (
        ("terminal-midpoint", two, F(1), (F(65, 4),), ((F(1), F(-1)),)),
        ("half-time-asymmetric", two, F(1, 2), (F(131, 16),), ((F(1), F(-2)),)),
        ("terminal-d2", d2, F(3, 2), (F(0), F(0)), ((F(1), F(-2), F(3)), (F(-1), F(4), F(-2)))),
    )
    rows = []
    for label, c, moment, point, h in cases:
        value, report, request = ask(c, moment, point, h, "actual-" + label)
        actual, entries = save_query_pair(label, request, report["result_bytes"])
        rows.append({"label": label, "actual_query_bytes": actual[0], "actual_result_bytes": actual[1],
                     "candidate_sha256": c.candidate_sha256, "io": entries, "execution": report["execution"]})
    return {"context_count": 2, "query_count": 3, "producer_called": False,
            "loads": (load_two, load_d2), "training_readbacks": (reads_two, reads_d2),
            "queries": tuple(rows), "native_execution": False, "economic_credit": 0}

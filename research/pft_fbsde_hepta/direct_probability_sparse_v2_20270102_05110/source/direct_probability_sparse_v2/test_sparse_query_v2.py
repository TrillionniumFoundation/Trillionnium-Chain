"""Six fixed query/load groups using handwritten candidates, not producer output."""
import copy
import json
import unittest
from dataclasses import FrozenInstanceError
from fractions import Fraction
from common_dyadic_heat_v1.heat_independent_budget import OracleRefusal
from .sparse_fixtures import hand_candidate, query_bytes, canonical, rational
from .sparse_load import prepare_sparse_field_bytes
from .sparse_query_api import query_sparse_field_bytes


def exact(value):
    return Fraction(int(value["n"]), int(value["d"]))


class SparseQueryTests(unittest.TestCase):
    def load(self, case):
        context, report = prepare_sparse_field_bytes(*hand_candidate(case))
        self.assertIsNotNone(context)
        self.assertEqual(report["status"], "accepted")
        self.assertTrue(report["manifest_reparsed_for_extraction"])
        return context

    def result(self, context, raw):
        output = query_sparse_field_bytes(context, raw)
        return json.loads(output["result_bytes"]), output["execution"]

    def test_01_constant_inactive_and_immutable_load(self):
        context = self.load("A")
        record, cost = self.result(context, query_bytes(context, 999, kind="token_probability", token=7))
        self.assertEqual(exact(record["probabilities"][0]["actual"]), Fraction(3263, 206045184))
        self.assertEqual(record["probabilities"][0]["ideal_lower"], record["probabilities"][0]["ideal_upper"])
        self.assertIsNone(record["kernel"])
        self.assertFalse(cost["kernel_evaluated"])
        active, unused = self.result(context, query_bytes(context, 999, kind="token_probability", token=42))
        self.assertEqual(exact(active["probabilities"][0]["actual"]), Fraction(41906495, 206045184))
        with self.assertRaises(FrozenInstanceError):
            context.vocabulary = 1
        with self.assertRaises(TypeError):
            context.states[0][0] = Fraction(99)

    def test_02_collision_constant_argmax(self):
        context = self.load("B")
        record, unused = self.result(context, query_bytes(context, -3, kind="argmax"))
        self.assertEqual(record["argmax"]["status"], "unique")
        self.assertEqual(record["argmax"]["unique_token_id"], 2)
        self.assertTrue(record["argmax"]["inactive_classes_excluded_by_full_mass"])
        self.assertEqual(tuple(p["token_id"] for p in record["probabilities"]), (2, 50000))

    def test_03_symmetric_unseen_point_exact_tie(self):
        context = self.load("C")
        record, unused = self.result(context, query_bytes(context, 1, 2, kind="argmax"))
        self.assertEqual(record["argmax"]["status"], "proved_tie")
        self.assertEqual(record["argmax"]["proved_tie_token_ids"], [2, 50000])
        for probability in record["probabilities"]:
            self.assertEqual(exact(probability["actual"]), Fraction(20954879, 206045184))
            self.assertEqual(probability["ideal_lower"], probability["ideal_upper"])

    def test_04_far_shift_and_unresolved_active_winner(self):
        context = self.load("C")
        record, unused = self.result(context, query_bytes(context, 1000000000, kind="argmax"))
        self.assertEqual(record["argmax"]["unique_token_id"], 50000)
        self.assertGreater(exact(record["kernel"]["minimum_distance"]), 0)
        self.assertIn(Fraction(0), tuple(exact(v) for v in record["kernel"]["shifted_arguments"]))
        uncertain, unused = self.result(context, query_bytes(context, 32769, 65536, kind="argmax",
                                                             exp_bits=1, gate_bits=1))
        self.assertEqual(uncertain["argmax"]["status"], "inconclusive")
        self.assertEqual(uncertain["argmax"]["possible_token_ids"], [2, 50000])
        self.assertTrue(uncertain["argmax"]["inactive_classes_excluded_by_full_mass"])

    def test_05_query_binding_budget_and_serialization(self):
        context = self.load("D")
        original = json.loads(query_bytes(context, 0, kind="argmax"))
        cases = []
        item = copy.deepcopy(original); item["t"] = rational(1)
        cases.append((item, "sparse_query_time"))
        item = copy.deepcopy(original); item["candidate_sha256"] = "1" * 64
        cases.append((item, "sparse_query_binding"))
        item = copy.deepcopy(original); item["request"] = {"kind": "token_probability", "token_id": 2}
        cases.append((item, "sparse_small_integer"))
        item = copy.deepcopy(original); item["precision"]["gate_bits"] = 0
        cases.append((item, "sparse_small_integer"))
        item = copy.deepcopy(original); item["limits"]["work_units"] = 1
        cases.append((item, "oracle_work_limit"))
        for item, code in cases:
            with self.subTest(code=code):
                with self.assertRaises(OracleRefusal) as caught:
                    query_sparse_field_bytes(context, canonical(item))
                self.assertEqual(caught.exception.code, code)
                self.assertFalse(caught.exception.sparse_query_progress["semantic_completed_before_raise"])
        with self.assertRaises(OracleRefusal) as caught:
            query_sparse_field_bytes(context, canonical(original), budget=object())
        self.assertEqual(caught.exception.code, "oracle_budget_type")
        with self.assertRaises(OracleRefusal) as caught:
            query_sparse_field_bytes(object(), b"{}")
        self.assertEqual(caught.exception.code, "sparse_query_unprepared")
        item = copy.deepcopy(original); item["query_id"] = "q"; item["limits"]["document_bytes"] = 1024
        raw = canonical(item)
        self.assertLessEqual(len(raw), 1024)
        with self.assertRaises(OracleRefusal) as caught:
            query_sparse_field_bytes(context, raw)
        self.assertEqual(caught.exception.code, "sparse_output_bytes")
        self.assertTrue(caught.exception.sparse_query_progress["semantic_completed_before_raise"])

    def test_06_invalid_candidate_and_inconclusive_load(self):
        arguments = hand_candidate("D")
        candidate = json.loads(arguments[3])
        changes = []
        item = copy.deepcopy(candidate); item["active_readout_numerators"][0][0] = "65537"
        changes.append(item)
        item = copy.deepcopy(candidate); item["inactive_readout_numerator"] = "22529"
        changes.append(item)
        item = copy.deepcopy(candidate); item["active_label_ids"] = [1, 0]
        changes.append(item)
        item = copy.deepcopy(candidate); item["schema"] = "hepta.direct-probability-field.candidate.v1"
        changes.append(item)
        for item in changes:
            with self.subTest(candidate=item["active_label_ids"], schema=item["schema"]):
                with self.assertRaises(OracleRefusal):
                    prepare_sparse_field_bytes(*arguments[:3], canonical(item))
        with self.assertRaises(OracleRefusal):
            prepare_sparse_field_bytes(arguments[0], arguments[1], arguments[2] + b" ", arguments[3])
        arguments = hand_candidate("B"); candidate = json.loads(arguments[3])
        candidate["active_readout_numerators"] = [["402432", "5364046592"]]
        context, report = prepare_sparse_field_bytes(*arguments[:3], canonical(candidate))
        self.assertIsNone(context)
        self.assertEqual(report["status"], "inconclusive")
        self.assertFalse(report["prepared"])

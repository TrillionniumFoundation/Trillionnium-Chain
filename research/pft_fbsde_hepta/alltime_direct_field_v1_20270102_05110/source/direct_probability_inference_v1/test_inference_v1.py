"""Six frozen functional groups; source/static delivery does not run this file."""
import copy
import unittest
from dataclasses import FrozenInstanceError, fields
from fractions import Fraction as F

from common_dyadic_heat_v1.heat_independent_budget import OracleBudget, OracleRefusal
from direct_probability_reader_v1.reader_fixtures import encode_json
from .inference_load import prepare_field_bytes
from .inference_api import query_field_bytes
from .inference_fixtures import (
    hand_packet, query_packet, query_object, decode_result, read_rat,
    probabilities, bad_candidate_packet,
)


class DirectProbabilityInferenceV1Tests(unittest.TestCase):
    def test_01_constant_context_reuse(self):
        context, load = prepare_field_bytes(*hand_packet("collision"))
        self.assertTrue(load["prepared"])
        self.assertEqual(load["status"], "accepted")
        self.assertGreater(load["reader_new_numeric_admitted_operations"], 0)
        def immutable(value):
            if type(value) is tuple:
                return all(immutable(child) for child in value)
            return type(value) in (bytes, str, int, F)
        self.assertTrue(all(immutable(getattr(context, f.name))
                            for f in fields(context) if f.name != "_seal"))
        with self.assertRaises(FrozenInstanceError):
            context.scale = F(9)
        first = query_field_bytes(context, query_packet(context, (F(0),), query_id="constant-0"))
        external = OracleBudget(8192, 2000000)
        external.integer(7)
        second = query_field_bytes(context, query_packet(context, (F(123),),
                                                            query_id="constant-123"),
                                   budget=external)
        for packet in (first, second):
            result = decode_result(packet)
            self.assertEqual(probabilities(result), (F(165, 256), F(91, 256)))
            for value, interval in zip(probabilities(result),
                                       result["semantic"]["ideal_probability_enclosures"]):
                self.assertEqual(read_rat(interval["lower"]), value)
                self.assertEqual(read_rat(interval["upper"]), value)
            self.assertEqual(result["argmax"]["unique_index"], 0)
            self.assertFalse(packet["execution"]["load_repeated"])
            self.assertFalse(packet["execution"]["load_cost_included_in_query_totals"])
        self.assertEqual(second["execution"]["numeric_before"]["admitted"], 1)

    def test_02_two_centers_unseen_symmetric_point(self):
        context, unused = prepare_field_bytes(*hand_packet("two_states"))
        packet = query_field_bytes(context, query_packet(context, (F(1, 2),)))
        result = decode_result(packet)
        self.assertEqual(probabilities(result), (F(57, 128), F(71, 128)))
        self.assertEqual(result["kernel"]["gate_numerators"], ["32768", "32768"])
        self.assertEqual(tuple(read_rat(v) for v in result["kernel"]["shifted_arguments"]),
                         (F(0), F(0)))
        self.assertEqual(read_rat(result["kernel"]["gate_row_l1_error_upper"]), F(0))
        self.assertEqual(result["argmax"]["status"], "unique")
        self.assertEqual(result["argmax"]["unique_index"], 1)

    def test_03_far_from_both_centers_shift(self):
        context, unused = prepare_field_bytes(*hand_packet("two_states"))
        packet = query_field_bytes(context, query_packet(context, (F(2 ** 20),)))
        result = decode_result(packet)
        self.assertEqual(read_rat(result["kernel"]["minimum_distance"]),
                         F(32 * (2 ** 20 - 1) ** 2))
        self.assertEqual(tuple(read_rat(v) for v in result["kernel"]["shifted_arguments"]),
                         (F(2 ** 26 - 32), F(0)))
        self.assertEqual(result["kernel"]["gate_numerators"], ["0", "65536"])
        self.assertEqual(result["kernel"]["exp_branches"],
                         {"zero_anchor": 1, "proved_tail": 1, "finite_taylor": 0})
        self.assertEqual(read_rat(result["kernel"]["gate_row_l1_error_upper"]),
                         F(2, 2 ** 32 + 1))
        self.assertEqual(probabilities(result), (F(11, 64), F(53, 64)))
        self.assertEqual(result["argmax"]["unique_index"], 1)

    def test_04_proved_tie_and_inconclusive_argmax(self):
        constant, unused = prepare_field_bytes(*hand_packet("balanced"))
        tied = decode_result(query_field_bytes(constant, query_packet(constant, (F(0),))))
        self.assertEqual(probabilities(tied), (F(1, 2), F(1, 2)))
        self.assertEqual(tied["argmax"]["status"], "proved_tie")
        self.assertEqual(tied["argmax"]["proved_tie_indices"], [0, 1])
        context, unused = prepare_field_bytes(*hand_packet("two_states"))
        packet = query_field_bytes(context, query_packet(context, (F(63, 128),),
                                                         exp_bits=1, gate_bits=1))
        uncertain = decode_result(packet)
        self.assertEqual(probabilities(uncertain), (F(57, 128), F(71, 128)))
        self.assertEqual(uncertain["argmax"]["status"], "inconclusive")
        self.assertEqual(uncertain["argmax"]["possible_indices"], [0, 1])
        self.assertEqual(uncertain["argmax"]["saved_argmax_indices"], [1])

    def test_05_query_contract_rejections(self):
        context, unused = prepare_field_bytes(*hand_packet("two_states"))
        base = query_object(context, (F(1, 2),))
        bad = []
        for name in ("task_sha256", "dataset_sha256", "candidate_sha256", "encoder_sha256"):
            item = copy.deepcopy(base)
            item[name] = "c" * 64
            bad.append((name, encode_json(item)))
        item = copy.deepcopy(base); item["t"] = {"n": "1", "d": "1"}
        bad.append(("nonzero-time", encode_json(item)))
        item = copy.deepcopy(base); item["unregistered"] = True
        bad.append(("unknown-key", encode_json(item)))
        item = copy.deepcopy(base); item["x"] = [0.5]
        bad.append(("float-coordinate", encode_json(item)))
        item = copy.deepcopy(base); item["precision"]["exp_bits"] = 0
        bad.append(("precision", encode_json(item)))
        item = copy.deepcopy(base); item["x"] = []
        bad.append(("dimension", encode_json(item)))
        raw = encode_json(base)
        bad.append(("duplicate", raw[:-1] + b',"t":{"n":"0","d":"1"}}'))
        self.assertEqual(len(bad), 10)
        for name, raw in bad:
            with self.subTest(name=name):
                with self.assertRaises(OracleRefusal) as raised:
                    query_field_bytes(context, raw)
                self.assertFalse(raised.exception.inference_semantic_completed_before_raise)
                self.assertIsNone(raised.exception.inference_query_numeric_accounting_at_raise)

    def test_06_load_and_query_budget_boundaries(self):
        absent, report = prepare_field_bytes(*hand_packet("unproved_valid_field"))
        self.assertIsNone(absent)
        self.assertEqual(report["status"], "inconclusive")
        self.assertIsNone(report["context_extraction_codec_accounting"])
        with self.assertRaises(OracleRefusal) as raised:
            prepare_field_bytes(*bad_candidate_packet())
        self.assertEqual(raised.exception.code, "reader_candidate_binding")
        context, unused = prepare_field_bytes(*hand_packet("two_states"))
        cases = []
        item = query_object(context, (F(1, 2),), exp_bits=129)
        cases.append(("precision", encode_json(item), "inference_integer_range", False))
        item = query_object(context, (F(1, 2),)); item["limits"]["work_units"] = 1
        cases.append(("work", encode_json(item), "oracle_work_limit", False))
        item = query_object(context, (F(63, 128),), exp_bits=128)
        item["limits"]["temporary_bits"] = 512
        cases.append(("temporary", encode_json(item), "oracle_temporary_bits", False))
        item = query_object(context, (F(1, 2),)); item["limits"]["document_bytes"] = 1024
        cases.append(("serialize", encode_json(item), "producer_output_bytes", True))
        cases.append(("raw-bytes", b" " * 65537, "reader_bytes_limit", False))
        for name, raw, expected, completed in cases:
            with self.subTest(name=name):
                with self.assertRaises(OracleRefusal) as raised:
                    query_field_bytes(context, raw)
                self.assertEqual(raised.exception.code, expected)
                self.assertEqual(raised.exception.inference_semantic_completed_before_raise, completed)
                account = raised.exception.inference_query_numeric_accounting_at_raise
                if name in ("work", "temporary", "serialize"):
                    self.assertGreater(account["attempted"], 0)
                    self.assertGreater(account["refused"], 0)
        with self.assertRaises(OracleRefusal) as raised:
            query_field_bytes(context, query_packet(context, (F(1, 2),)), budget=object())
        self.assertEqual(raised.exception.code, "oracle_budget_type")
        self.assertIsNone(raised.exception.inference_query_numeric_accounting_at_raise)


if __name__ == "__main__":
    unittest.main()

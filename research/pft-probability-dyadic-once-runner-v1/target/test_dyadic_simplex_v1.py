"""Six fixed synthetic groups; never executed during source/static preparation."""
import copy
from fractions import Fraction as F
import unittest
from unittest.mock import patch

from dyadic_simplex_common import DyadicError
from dyadic_simplex_writer import quantize_row, to_record
from dyadic_simplex_verifier import verify_row


class DyadicSimplexTests(unittest.TestCase):
    def pair(self, anchor, candidate, lower, p, expected, **kwargs):
        allocation = quantize_row(anchor, candidate, lower, p, **kwargs)
        record = to_record(allocation)
        report = verify_row(anchor, candidate, lower, p, record, **kwargs)
        self.assertEqual(report["status"], "verified", report)
        self.assertEqual(allocation.values, tuple(expected))
        self.assertEqual(sum(allocation.values, F(0)), F(1))
        self.assertTrue(all(value >= bound for value, bound
                            in zip(allocation.values, lower)))
        self.assertTrue(all((value * (1 << p)).denominator == 1
                            for value in allocation.values))
        self.assertEqual(tuple(F.from_float(value) for value in
                               allocation.binary64_values), allocation.values)
        self.assertEqual(report["economic_credit"], 0)
        self.assertFalse(report["native_pon_eligible"])
        self.assertFalse(report["writer_receipt_truth_verified"])
        return allocation, record, report

    def reject(self, anchor, candidate, lower, p, code, status="refused", **kwargs):
        with self.assertRaises(DyadicError) as caught:
            quantize_row(anchor, candidate, lower, p, **kwargs)
        self.assertEqual(caught.exception.code, code)
        self.assertEqual(caught.exception.status, status)
        self.assertGreater(caught.exception.receipt["operations"], 0)
        readback = verify_row(anchor, candidate, lower, p, {}, **kwargs)
        self.assertEqual(readback["status"], status, readback)
        self.assertEqual(readback["code"], code, readback)

    def test_01_largest_remainders_and_ties(self):
        self.pair((F(1, 2), F(1, 2)), (F(1, 3), F(2, 3)), (F(0), F(0)),
                  2, (F(1, 4), F(3, 4)))
        tie = self.pair((F(1, 2), F(1, 2)), (F(3, 8), F(5, 8)),
                        (F(0), F(0)), 2, (F(1, 2), F(1, 2)))
        self.assertEqual(tie[1]["allocation"]["selected_indices"], [0])
        three = self.pair((F(1, 4), F(1, 4), F(1, 2)), (F(1, 3),) * 3,
                          (F(0),) * 3, 2, (F(1, 2), F(1, 4), F(1, 4)))
        self.assertEqual(three[1]["allocation"]["selected_indices"], [0])

    def test_02_exact_slack_boundaries_and_dimension_one(self):
        row = (F(1, 2), F(1, 4), F(1, 4))
        exact = self.pair(row, row, row, 2, row, coefficients=(F(1), F(2), F(3)))
        self.assertEqual(exact[1]["allocation"]["case"], "zero_original_slack")
        self.assertEqual(exact[0].inner_gap, F(0))
        self.pair((F(1),), (F(1),), (F(0),), 1, (F(1),), coefficients=(F(2),))
        self.pair((F(1),), (F(1),), (F(1, 2),), 1, (F(1),),
                  coefficients=(F(0),), delta=F(1, 2), retention=F(1, 2))
        zero = self.pair((F(1), F(0)), (F(1), F(0)), (F(0), F(0)),
                         1, (F(1), F(0)))
        self.assertIsNone(zero[0].inner_gap)
        with self.assertRaises(DyadicError) as caught:
            quantize_row((F(1), F(0)), (F(1), F(0)), (F(0), F(0)),
                         1, coefficients=(F(0), F(0)))
        self.assertEqual(caught.exception.code, "saved_nonpositive")

    def test_03_actual_saved_gap_and_probability_contract(self):
        anchor, candidate = (F(3, 4), F(1, 4)), (F(5, 8), F(3, 8))
        lower, coefficients = (F(9, 16), F(3, 16)), (F(5, 2), F(3, 2))
        kwargs = dict(coefficients=coefficients, delta=F(1, 8), retention=F(3, 4))
        coarse = self.pair(anchor, candidate, lower, 2, anchor, **kwargs)
        self.assertEqual(coarse[1]["allocation"]["case"], "zero_rounded_slack")
        self.assertEqual(coarse[0].inner_gap, F(1, 2))
        fine = self.pair(anchor, candidate, lower, 4, candidate, **kwargs)
        self.assertEqual(fine[0].inner_gap, F(0))
        self.assertTrue(fine[2]["feasibility"]["delta_floor"])
        self.assertTrue(fine[2]["feasibility"]["retention"])
        self.assertEqual(fine[2]["probability_contract"]["parent_anchor"],
                         [{"n": "3", "d": "4"}, {"n": "1", "d": "4"}])
        counts = (F(1, 4), F(3, 4))
        self.assertEqual(tuple(value + F(3) * old
                               for value, old in zip(counts, anchor)), coefficients)

    def test_04_binary64_precision_and_maximum_dimension(self):
        D = 1 << 53
        expected = (F(D // 3 + 1, D), F((2 * D) // 3, D))
        answer = self.pair((F(1, 2), F(1, 2)), (F(1, 3), F(2, 3)),
                           (F(0), F(0)), 53, expected)
        self.assertEqual(sum(answer[0].binary64_values), 1.0)
        uniform = (F(1, 32),) * 32
        self.pair(uniform, uniform, (F(0),) * 32, 5, uniform,
                  coefficients=(F(0),) * 32)

    def test_05_invalid_inputs_and_budget_rejections(self):
        b, q, lower = (F(1, 2), F(1, 2)), (F(1, 2), F(1, 2)), (F(0), F(0))
        for bad_p in (0, 54, True):
            with self.subTest(p=bad_p):
                with self.assertRaises(DyadicError) as caught:
                    quantize_row(b, q, lower, bad_p)
                self.assertEqual(caught.exception.code, "precision")
                self.assertEqual(verify_row(b, q, lower, bad_p, {})["code"], "precision")
        self.reject((1, F(0)), q, lower, 2, "fraction_required")
        self.reject(b, (0.5, F(1, 2)), lower, 2, "fraction_required")
        self.reject(b, (True, F(0)), lower, 2, "fraction_required")
        self.reject((F(1, 3), F(2, 3)), q, lower, 2, "anchor_grid")
        self.reject((F(1, 4), F(1, 4)), q, lower, 2, "simplex")
        self.reject(b, q, (F(-1), F(0)), 2, "negative_probability")
        self.reject(b, q, (F(3, 4), F(0)), 2, "anchor_lower")
        self.reject(b, (F(0), F(1)), (F(1, 4), F(0)), 2, "candidate_lower")
        self.reject(b, q, lower, 2, "negative_coefficient", coefficients=(F(-1), F(1)))
        self.reject(b, q, lower, 2, "dimension", coefficients=(F(1),))
        self.reject(b, q, lower, 2, "probability_contract", delta=F(1, 8))
        self.reject(b, q, lower, 2, "probability_contract",
                    delta=F(1, 2), retention=F(1, 2))
        self.reject(b, q, lower, 2, "lower_contract",
                    delta=F(1, 8), retention=F(3, 4))
        too_many = (F(1, 33),) * 33
        with self.assertRaises(DyadicError) as caught:
            quantize_row(too_many, too_many, (F(0),) * 33, 2)
        self.assertEqual((caught.exception.status, caught.exception.code),
                         ("budget_exhausted", "dimension_budget"))
        self.assertEqual(verify_row(too_many, too_many, (F(0),) * 33, 2, {})["status"],
                         "budget_exhausted")
        tiny = F(1, 1 << 8192)
        self.reject(b, (tiny, F(1) - tiny), lower, 2, "input_bits", "budget_exhausted")
        A, B = (1 << 5000) + 1, (1 << 5000) + 3
        self.reject(b, q, (F(1, A), F(1, B)), 2, "working_bits", "budget_exhausted")

    def test_06_corrupted_outputs_and_independent_reader(self):
        anchor, q, lower = (F(1, 2), F(1, 2)), (F(3, 8), F(5, 8)), (F(0), F(0))
        answer, record, _ = self.pair(anchor, q, lower, 2, anchor)
        with patch("dyadic_simplex_writer.quantize_row",
                   side_effect=AssertionError("reader called writer")):
            self.assertEqual(verify_row(anchor, q, lower, 2, record)["status"], "verified")
        mutations = []
        bad = copy.deepcopy(record); bad["units"][0] += 1
        mutations.append(("mass", bad, "saved_simplex"))
        bad = copy.deepcopy(record); bad["units"][0] = True
        mutations.append(("bool unit", bad, "record_integer"))
        bad = copy.deepcopy(record); bad["binary64_hex"][0] = float(F(1, 4)).hex()
        mutations.append(("hex", bad, "binary64_roundtrip"))
        bad = copy.deepcopy(record); bad["request_sha256"] = "0" * 64
        mutations.append(("binding", bad, "request_binding"))
        bad = copy.deepcopy(record); bad["values"][0] = {"n": "2", "d": "4"}
        mutations.append(("unreduced", bad, "rational_canonical"))
        bad = copy.deepcopy(record); bad["feasibility"]["exact_simplex"] = 1
        mutations.append(("boolean claim", bad, "record_value"))
        bad = copy.deepcopy(record); bad["units"] = [1, 3]
        bad["values"] = [{"n": "1", "d": "4"}, {"n": "3", "d": "4"}]
        bad["binary64_hex"] = [float(F(1, 4)).hex(), float(F(3, 4)).hex()]
        bad["allocation"]["selected_indices"] = [1]
        mutations.append(("tie index", bad, "rounding_order"))
        for label, corrupted, code in mutations:
            with self.subTest(corruption=label):
                report = verify_row(anchor, q, lower, 2, corrupted)
                self.assertEqual((report["status"], report["code"]), ("refused", code))
        oversized = copy.deepcopy(record); oversized["extra"] = "x" * 2501
        self.assertEqual(verify_row(anchor, q, lower, 2, oversized)["status"],
                         "budget_exhausted")
        parent, candidate = (F(3, 4), F(1, 4)), (F(5, 8), F(3, 8))
        lo, coeff = (F(9, 16), F(3, 16)), (F(5, 2), F(3, 2))
        gap_record = to_record(quantize_row(parent, candidate, lo, 2, coefficients=coeff))
        gap_record["inner_gap"] = {"n": "0", "d": "1"}
        self.assertEqual(verify_row(parent, candidate, lo, 2, gap_record,
                                    coefficients=coeff)["code"], "inner_gap")
        self.assertEqual(verify_row(parent, candidate, lo, 2,
                                    to_record(quantize_row(parent, candidate, lo, 2,
                                                          coefficients=coeff)),
                                    coefficients=(F(2), F(2)))["code"], "request_binding")


if __name__ == "__main__":
    unittest.main()

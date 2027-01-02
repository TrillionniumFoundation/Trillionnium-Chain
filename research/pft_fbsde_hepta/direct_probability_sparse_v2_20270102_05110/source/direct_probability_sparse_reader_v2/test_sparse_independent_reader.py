"""Seven frozen groups, fifteen reader calls; never run during source preparation."""
import json
import unittest
from fractions import Fraction

from common_dyadic_heat_v1.heat_independent_budget import OracleBudget, OracleRefusal
from .sparse_independent_reader import verify_sparse_field_bytes
from .sparse_reader_hand_fixtures import encode, fixture, rebind, sha


class SparseIndependentReaderTests(unittest.TestCase):
    def _call(self, arguments, expected, budget=None):
        with self.assertRaises(OracleRefusal) as caught:
            verify_sparse_field_bytes(*arguments, budget=budget)
        error = caught.exception
        self.assertEqual(error.code, expected)
        self.assertGreater(error.scope_accounting["codec"]["attempted"], 0)
        return error

    def test_01_one_active_and_zero_weight(self):
        arguments = fixture("one_active_zero_weight")
        report = verify_sparse_field_bytes(*arguments)
        self.assertEqual(report["status"], "accepted")
        self.assertEqual(report["rebuilt"]["active_label_ids"], (2,))
        self.assertEqual(report["rebuilt"]["inactive_count"], 7)
        self.assertEqual(report["rebuilt"]["raw_to_group"], (0, 0, None))
        self.assertEqual(report["rebuilt"]["original_counts"], ((3,),))
        self.assertEqual(report["rebuilt"]["p_star"], ((Fraction(25, 32),),))
        self.assertEqual(report["rebuilt"]["beta"], Fraction(19, 512))
        self.assertEqual(report["rebuilt"]["Qt"], 512)
        self.assertEqual(report["risk"]["residual"]["max_abs"], 0)
        self.assertEqual(report["source"]["l1_error_upper"], (Fraction(0),))
        self.assertLessEqual(report["risk"]["risk_upper"], Fraction(1, 8))
        self.assertEqual(report["candidate_sha256"], sha(arguments[3]))
        self.assertTrue(report["vocabulary"]["token_mapping_bytes_verified"])
        self.assertFalse(report["tokenizer_behavior_authenticated"])
        self.assertFalse(report["disk_readback_performed_by_this_reader"])

    def test_02_full_support_signed_logs(self):
        report = verify_sparse_field_bytes(*fixture("full_support_signed"))
        self.assertEqual(report["status"], "accepted")
        self.assertEqual(report["rebuilt"]["Qt"], 32)
        self.assertIsNone(report["rebuilt"]["inactive_target_numerator"])
        self.assertEqual(report["rebuilt"]["inactive_count"], 0)
        self.assertEqual(report["rebuilt"]["p_star"],
                         ((Fraction(2, 3), Fraction(1, 3)),))
        terms = report["risk"]["observed_terms"]
        self.assertEqual(tuple(row["log_ratio_argument"] for row in terms),
                         (Fraction(64, 63), Fraction(32, 33)))
        self.assertLess(terms[1]["log_ratio_upper"], 0)
        self.assertGreaterEqual(report["risk"]["risk_upper"], 0)
        self.assertTrue(report["risk"]["signed_terms_retained"])
        self.assertFalse(report["risk"]["smoothed_target_quadratic_KL_bound_used"])

    def test_03_two_state_gaussian_source(self):
        report = verify_sparse_field_bytes(*fixture("two_state_exact_target"))
        self.assertEqual(report["status"], "accepted")
        self.assertEqual(report["rebuilt"]["scale"], 16)
        self.assertEqual(report["rebuilt"]["separation_squared"], 1)
        self.assertEqual(report["risk"]["residual"]["max_abs"], 0)
        self.assertEqual(report["source"]["exp_calls"], 4)
        self.assertEqual(report["source"]["exp_branches"], {"zero_anchor": 2, "proved_tail": 2})
        for error in report["source"]["l1_error_upper"]:
            self.assertGreater(error, 0)
            self.assertLessEqual(error, Fraction(1, 32768))
        self.assertEqual(report["risk"]["actual_saved_column_spans"],
                         (Fraction(21, 32), Fraction(21, 32)))
        self.assertLessEqual(report["risk"]["risk_upper"], Fraction(1, 8))
        self.assertFalse(report["candidate_generation_history_verified"])

    def test_04_well_formed_inconclusive(self):
        report = verify_sparse_field_bytes(*fixture("two_state_inconclusive"))
        self.assertEqual(report["status"], "inconclusive")
        self.assertGreater(report["risk"]["lower_bound_on_computed_comparison"],
                           Fraction(1, 2))
        self.assertEqual(report["risk"]["actual_saved_column_spans"], (0, 0))
        self.assertEqual(tuple(row["log_ratio_argument"]
                               for row in report["risk"]["observed_terms"]),
                         (Fraction(7, 4), Fraction(7, 4)))
        self.assertEqual(report["risk"]["residual"]["max_abs"], Fraction(21, 64))

    def test_05_actual_candidate_and_binding_rejections(self):
        args = fixture("full_support_signed")
        candidate = json.loads(args[3])
        candidate["target_denominator"] = "128"
        candidate["active_target_numerators"] = [["84", "44"]]
        self._call((*args[:3], encode(candidate)), "reader_candidate_targets")
        args = fixture("one_active_zero_weight")
        candidate = json.loads(args[3])
        candidate["inactive_readout_numerator"] = "153"
        self._call((*args[:3], encode(candidate)), "reader_candidate_grid")
        args = fixture("two_state_exact_target")
        candidate = json.loads(args[3])
        candidate["active_readout_numerators"][0] = ["8192", "0"]
        self._call((*args[:3], encode(candidate)), "reader_saved_floor")
        args = fixture("one_active_zero_weight")
        candidate = json.loads(args[3])
        candidate["gate_numerators"] = [["255"]]
        self._call((*args[:3], encode(candidate)), "reader_saved_gate_simplex")
        self._call((args[0], args[1] + b" ", args[2], args[3]), "reader_dataset_binding")

    def test_06_complete_vocabulary_and_byte_cap(self):
        args = fixture("one_active_zero_weight")
        task, dataset, vocabulary, candidate = (json.loads(x) for x in args)
        vocabulary["entries"].pop()
        self._call(rebind(task, dataset, vocabulary, candidate), "reader_vocabulary_coverage")
        task, dataset, vocabulary, candidate = (json.loads(x) for x in args)
        vocabulary["entries"][0]["token_bytes_base64"] = "Zg"
        self._call(rebind(task, dataset, vocabulary, candidate), "reader_token_base64")
        self._call((args[0], args[1], b" " * 4194305, args[3]), "reader_document_bytes")

    def test_07_fixed_budget_and_log_profile_refusals(self):
        args = fixture("full_support_signed")
        work = OracleBudget(65536, 1)
        error = self._call(args, "oracle_work_limit", work)
        self.assertGreater(error.scope_accounting["numeric"]["computed"], 0)
        self.assertEqual(error.scope_accounting["numeric"], work.record())
        narrow = OracleBudget(512, 20000000)
        error = self._call(args, "oracle_temporary_bits", narrow)
        self.assertEqual(error.reader_phase, "independent_saved_risk")
        self.assertGreater(narrow.record()["computed"], 0)
        self.assertGreater(narrow.record()["attempted"], narrow.record()["admitted"])
        task, dataset, vocabulary, candidate = (json.loads(x) for x in args)
        task["solver_plan"]["log_terms"] = 31
        candidate["solver_plan"]["log_terms"] = 31
        self._call(rebind(task, dataset, vocabulary, candidate), "reader_small_integer")


FROZEN_TEST_ORDER = (
    "test_01_one_active_and_zero_weight", "test_02_full_support_signed_logs",
    "test_03_two_state_gaussian_source", "test_04_well_formed_inconclusive",
    "test_05_actual_candidate_and_binding_rejections",
    "test_06_complete_vocabulary_and_byte_cap",
    "test_07_fixed_budget_and_log_profile_refusals")
EXPECTED_PUBLIC_CALLS = {"attempts": 15, "returns": 4, "raises": 11}

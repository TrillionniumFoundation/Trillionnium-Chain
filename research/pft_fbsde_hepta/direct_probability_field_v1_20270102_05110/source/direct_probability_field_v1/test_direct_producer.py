"""Six fixed synthetic groups. Only the root's future once run executes them."""
import json
import unittest
from fractions import Fraction as F

from common_dyadic_heat_v1.heat_independent_budget import OracleBudget, OracleRefusal
from .direct_producer import produce_field_bytes
from .direct_neumann import neumann_integer_matrix
from .direct_arithmetic import largest_remainder
from .direct_fixtures import make_fixture, rebind_data, raw, digest, rat


class DirectProducerTests(unittest.TestCase):
    def _refused(self, task, data, code):
        with self.assertRaises(OracleRefusal) as failure:
            produce_field_bytes(task, data)
        error = failure.exception
        self.assertEqual(error.code, code)
        self.assertGreater(error.producer_progress["codec_accounting"]["admitted"], 0)
        return error

    def test_01_single_state_and_three_class_tie(self):
        task, data = make_fixture("single")
        result = produce_field_bytes(task, data)
        candidate = json.loads(result["candidate_bytes"])
        self.assertEqual(candidate["gate_numerators"], [["4294967296"]])
        self.assertEqual(candidate["readout_numerators"], [["848", "176"]])
        self.assertEqual(candidate["target_denominator"], "64")
        self.assertEqual(result["targets"]["p_star"], ((F(7, 8), F(1, 8)),))
        self.assertEqual(result["gate_report"]["source_l1_sufficient_upper"], F(0))
        self.assertEqual(result["readout_report"]["completed_neumann_levels"], 0)
        self.assertEqual(result["candidate_sha256"], digest(result["candidate_bytes"]))
        self.assertFalse(result["disk_write_performed"])
        self.assertFalse(result["independent_reader_performed"])
        self.assertEqual(result["economic_credit"], 0)
        task, data = make_fixture("three_tie")
        result = produce_field_bytes(task, data)
        candidate = json.loads(result["candidate_bytes"])
        self.assertEqual(candidate["target_denominator"], "384")
        self.assertEqual(candidate["target_numerators"], [["163", "163", "58"]])
        self.assertEqual(candidate["readout_numerators"], [["435", "435", "154"]])
        self.assertEqual(result["readout_report"]["lr_selected_indices"], ((0, 1),))

    def test_02_separated_labels_and_signed_algebra(self):
        task, data = make_fixture("two_hard")
        result = produce_field_bytes(task, data)
        candidate = json.loads(result["candidate_bytes"])
        self.assertEqual(candidate["scale"], rat(32))
        self.assertEqual(candidate["separation_squared"], rat(1))
        self.assertEqual(candidate["gate_numerators"], [["4294967296", "0"], ["0", "4294967296"]])
        self.assertEqual(candidate["target_numerators"], [["53", "11"], ["11", "53"]])
        self.assertEqual(candidate["readout_numerators"], [["848", "176"], ["176", "848"]])
        self.assertEqual(result["readout_report"]["completed_neumann_levels"], 6)
        self.assertEqual(result["readout_report"]["completed_dense_products"], 48)
        self.assertGreater(result["gate_report"]["source_l1_sufficient_upper"], F(0))
        self.assertFalse(result["matrix_inverse_used"])
        self.assertEqual(result["gradient_steps"], 0)
        # A separate algebra-only vector from the paper; it makes no Gaussian source claim.
        budget = OracleBudget(8192, 2000000)
        algebra = neumann_integer_matrix(((5, 3), (3, 5)), 8, ((7, 1), (1, 7)), 8, 2, budget)
        self.assertEqual(algebra["numerators"], ((340, 172), (172, 340)))
        self.assertEqual(algebra["denominator"], 512)
        self.assertEqual(algebra["completed_dense_products"], 16)
        self.assertFalse(algebra["gaussian_origin_verified_here"])
        saved = []
        for row in algebra["numerators"]:
            probabilities = tuple(budget.ratio(value, algebra["denominator"]) for value in row)
            values, unused = largest_remainder(probabilities, 32, budget)
            saved.append(values)
        self.assertEqual(tuple(saved), ((21, 11), (11, 21)))

    def test_03_exact_collision_and_zero_weight(self):
        task, data = make_fixture("collision")
        result = produce_field_bytes(task, data)
        candidate = json.loads(result["candidate_bytes"])
        self.assertEqual(candidate["group_weights"], ["4", "1"])
        self.assertEqual(candidate["raw_to_group"], [0, 0, 1, None])
        self.assertEqual(candidate["states"], [[rat(0)], [rat(1)]])
        self.assertEqual(candidate["target_denominator"], "64")
        self.assertEqual(candidate["target_numerators"], [["46", "18"], ["11", "53"]])
        self.assertEqual(candidate["readout_numerators"], [["736", "288"], ["176", "848"]])
        self.assertEqual(result["targets"]["total_weight"], 5)
        self.assertEqual(result["targets"]["q"], ((F(3, 4), F(1, 4)), (F(0), F(1))))
        self.assertEqual(result["original_label_risk_sufficient_upper"], F(9, 32))
        self.assertFalse(result["original_label_risk_actually_evaluated"])
        self.assertFalse(result["smoothed_target_quadratic_kl_used"])

    def test_04_identity_schema_and_zero_total_refusals(self):
        task, data = make_fixture("two_hard")
        self._refused(task, data + b" ", "producer_dataset_binding")
        changed = json.loads(data); changed["examples"][1]["id"] = changed["examples"][0]["id"]
        self._refused(*rebind_data(task, changed), "producer_duplicate_id")
        changed = json.loads(data)
        for row in changed["examples"]:
            row["weight"] = "0"
        error = self._refused(*rebind_data(task, changed), "producer_zero_total_weight")
        self.assertIsNone(error.producer_progress["numeric_accounting"])
        changed = json.loads(task); changed["unknown"] = 0
        self._refused(raw(changed), data, "producer_object_keys")
        changed = json.loads(data); changed["examples"][0]["x"] = [rat(0, 2)]
        self._refused(*rebind_data(task, changed), "producer_fraction_canonical")

    def test_05_invalid_fixed_numerical_plans(self):
        task, data = make_fixture("two_hard")
        alterations = (
            ({"tau": rat(1, 3)}, "producer_positive_dyadic"),
            ({"t": rat(1, 2)}, "producer_tolerance_plan"),
            ({"exp_bits": 4, "gate_bits": 4}, "producer_gate_precision"),
            ({"readout_bits": 7}, "producer_readout_precision"),
            ({"k": 1}, "producer_separation_plan"),
            ({"neumann_order": 0}, "producer_neumann_order"),
        )
        for changes, code in alterations:
            with self.subTest(changes=changes):
                changed = json.loads(task); changed["solver_plan"].update(changes)
                self._refused(raw(changed), data, code)

    def test_06_budget_and_late_serialization_refusals(self):
        task, data = make_fixture("two_hard")
        changed = json.loads(task); changed["limits"]["work_units"] = 1
        error = self._refused(raw(changed), data, "oracle_work_limit")
        spent = error.producer_progress["numeric_accounting"]
        self.assertEqual((spent["attempted"], spent["admitted"]), (2, 1))
        changed = json.loads(task); changed["limits"]["document_bytes"] = 1024
        error = self._refused(raw(changed), data, "producer_output_bytes")
        progress = error.producer_progress
        self.assertEqual(progress["phase"], "candidate_serialization")
        self.assertIn("fixed_neumann_and_readout_save", progress["completed_stages"])
        self.assertEqual(progress["completed_objects"]["readout"]["completed_dense_products"], 48)
        self.assertGreater(progress["numeric_accounting"]["admitted"], 1)
        self.assertIsNone(progress["candidate_bytes_if_completed"])

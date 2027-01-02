"""Frozen hand fixtures: first scientific execution belongs to the root once runner."""
import copy
import hashlib
import json
import unittest
from fractions import Fraction as F

from common_dyadic_heat_v1.heat_independent_budget import OracleBudget, OracleRefusal
from .reader_verify import verify_field_bytes
from .reader_fixtures import fixture_objects, fixture_packet, encode_objects, encode_json, rat


class DirectProbabilityIndependentReaderTests(unittest.TestCase):
    def refuse(self, packet, code, budget=None):
        with self.assertRaises(OracleRefusal) as caught:
            verify_field_bytes(*packet, budget=budget)
        error = caught.exception
        self.assertEqual(error.code, code)
        self.assertGreater(error.reader_codec_accounting_at_raise["admitted"], 0)
        if error.reader_numeric_accounting_at_raise is not None:
            self.assertGreater(error.reader_numeric_accounting_at_raise["admitted"], 0)
        return error

    def successful(self, name):
        packet, expected = fixture_packet(name)
        report = verify_field_bytes(*packet)
        self.assertEqual(report["status"], expected["status"])
        self.assertEqual(report["accepted"], expected["status"] == "accepted")
        for key in ("q", "p_star", "target_denominator", "target_numerators", "raw_to_group"):
            self.assertEqual(report["targets"][key], expected[key])
        self.assertEqual(report["total_weight"], expected["total_weight"])
        self.assertEqual(report["risk"]["residual_bound"], expected["residual"])
        if "e_phi" in expected:
            self.assertEqual(report["gaussian_origin"]["e_phi"], expected["e_phi"])
            self.assertEqual(report["risk"]["original_label_nll_excess_upper"],
                             expected["risk_upper"])
        self.assertEqual(report["candidate_sha256"], hashlib.sha256(packet[2]).hexdigest())
        self.assertTrue(report["actual_supplied_bytes_bound"])
        self.assertFalse(report["disk_readback_performed_by_this_function"])
        self.assertFalse(report["stored_bytes_authenticated"])
        self.assertFalse(report["encoder_execution_authenticated"])
        self.assertFalse(report["external_data_authenticated"])
        self.assertFalse(report["producer_execution_history_verified"])
        self.assertFalse(report["native_execution"])
        self.assertFalse(report["economic_credit_authorized"])
        self.assertFalse(report["gaussian_origin"]["producer_reported_error_used"])
        self.assertFalse(report["plan_check"]["planned_gate_error_used_for_actual_risk"])
        self.assertFalse(report["risk"]["q_tau_quadratic_kl_used"])
        self.assertGreater(report["new_numeric_admitted_operations"], 0)
        return report, expected

    def test_01_collision_zero_row_and_original_label_bound(self):
        report, _ = self.successful("collision")
        self.assertEqual(report["targets"]["positive_states"], ((F(0),),))
        self.assertEqual(report["targets"]["group_weights"], (F(3),))
        self.assertEqual(report["raw_example_ids"], ("e0", "e1", "e2"))
        self.assertEqual(report["gaussian_origin"]["exp_branches"],
                         {"zero_anchor": 1, "proved_tail": 0, "finite_taylor": 0})
        self.assertEqual(report["risk"]["residual_numerators"], ((-1048576, 1048576),))
        self.assertEqual(report["risk"]["original_label_nll_excess_upper"], F(25, 96))

    def test_02_two_states_tail_source_and_canonical_heat(self):
        report, _ = self.successful("two_states")
        self.assertEqual(report["gaussian_origin"]["exp_branches"],
                         {"zero_anchor": 2, "proved_tail": 2, "finite_taylor": 0})
        model = report["canonical_heat_model"]
        self.assertEqual(model["w0"], F(2))
        self.assertEqual(model["canonical_centers"], ((F(0),), (F(128),)))
        self.assertEqual(model["canonical_log_masses"], (F(0), F(4064)))
        self.assertTrue(model["t0_rbf_algebra_verified"])
        self.assertFalse(model["positive_rational_mass_profile"])
        self.assertFalse(model["transformed_fields_saved_explicitly"])
        self.assertFalse(model["trajectory_execution_verified"])

    def test_03_positive_frequency_floor_active_set(self):
        report, _ = self.successful("positive_floor")
        self.assertEqual(report["targets"]["p_star"], ((F(1, 8), F(1, 8), F(3, 4)),))
        self.assertEqual(report["targets"]["target_numerators"], ((29, 29, 134),))
        self.assertEqual(report["risk"]["residual_max_abs"], 8388608)

    def test_04_taylor_origin_is_not_the_producer_recipe_claim(self):
        report, expected = self.successful("two_states_taylor")
        error = report["gaussian_origin"]["e_phi"]
        self.assertGreater(error, expected["e_lower"])
        self.assertLessEqual(error, expected["e_upper"])
        self.assertLessEqual(report["risk"]["original_label_nll_excess_upper"],
                             expected["risk_upper_bound"])
        self.assertGreater(error, report["plan_check"]["conditional_gate_recipe_error"])
        self.assertEqual(report["gaussian_origin"]["exp_branches"],
                         {"zero_anchor": 2, "proved_tail": 0, "finite_taylor": 2})
        self.assertEqual(report["canonical_heat_model"]["canonical_centers"],
                         ((F(0),), (F(32),)))
        self.assertEqual(report["canonical_heat_model"]["canonical_log_masses"],
                         (F(0), F(248)))

    def test_05_valid_but_inconclusive_and_undefined_zero_weight(self):
        report, _ = self.successful("unproved_valid_field")
        self.assertFalse(report["accepted"])
        self.assertGreater(report["risk"]["original_label_nll_excess_upper"], F(1, 2))
        packet, _ = fixture_packet("zero_weight")
        error = self.refuse(packet, "reader_zero_weight")
        self.assertGreater(error.reader_numeric_accounting_at_raise["computed"], 0)

    def modified_packet(self, name, changes):
        dataset, task, candidate, _ = fixture_objects(name)
        objects = {"dataset": dataset, "task": task, "candidate": candidate}
        for path, value in changes:
            cursor = objects[path[0]]
            for key in path[1:-1]:
                cursor = cursor[key]
            cursor[path[-1]] = copy.deepcopy(value)
        return encode_objects(dataset, task, candidate)

    def test_06_binding_and_reconstructed_target_tampering(self):
        packet, _ = fixture_packet("two_states")
        bad = json.loads(packet[2])
        bad["task_sha256"] = "b" * 64
        self.refuse((packet[0], packet[1], encode_json(bad)), "reader_candidate_binding")
        cases = (
            ("two_states", ((("dataset", "examples", 0, "label"), 1),), "reader_target_binding"),
            ("two_states", ((("dataset", "examples", 0, "weight"), "2"),),
             "reader_group_weight_binding"),
            ("collision", ((("candidate", "raw_to_group", 2), 0),), "reader_mapping_binding"),
            ("two_states", ((("candidate", "target_denominator"), "128"),
                            (("candidate", "target_numerators"), [["92", "36"], ["22", "106"]])),
             "reader_target_denominator_binding"),
            ("two_states", ((("candidate", "target_numerators", 0), ["45", "19"]),),
             "reader_target_binding"),
            ("two_states", ((("candidate", "states", 0, 0), rat(F(1, 2))),),
             "reader_group_state_binding"),
            ("two_states", ((("candidate", "scale"), rat(F(31))),), "reader_scale_binding"),
            ("two_states", ((("candidate", "separation_squared"), rat(F(2))),),
             "reader_separation_binding"),
        )
        for name, changes, code in cases:
            with self.subTest(code=code, changes=changes):
                self.refuse(self.modified_packet(name, changes), code)

    def test_07_actual_saved_probability_and_representation_rejections(self):
        cases = (
            (((("candidate", "readout_numerators", 0), ["183", "72"]),),
             "reader_probability_mass"),
            (((("candidate", "readout_numerators", 0), ["225", "31"]),), "reader_saved_floor"),
            (((("candidate", "gate_numerators", 0), ["65535", "0"]),), "reader_probability_mass"),
            (((("candidate", "representation"), "positive-rational-mass-v0"),),
             "reader_candidate_domain"),
            (((("candidate", "physics", "sigma"), rat(F(2))),), "reader_candidate_task_parameters"),
            (((("candidate", "claimed_e_phi"), rat(F(0))),), "reader_object_fields"),
        )
        for changes, code in cases:
            with self.subTest(code=code, changes=changes):
                self.refuse(self.modified_packet("two_states", changes), code)

    def test_08_fixed_plan_codec_caps_and_retained_budget(self):
        for field, value, code in (
                ("readout_bits", 4, "reader_plan_readout_grid"),
                ("neumann_order", 0, "reader_plan_neumann_order")):
            packet = self.modified_packet("two_states", (
                (("task", "solver_plan", field), value),
                (("candidate", "solver_plan", field), value)))
            self.refuse(packet, code)
        budget = OracleBudget(8192, 7)
        self.assertEqual(budget.add(1, 2), 3)
        before = budget.record()
        packet, _ = fixture_packet("collision")
        error = self.refuse(packet, "oracle_work_limit", budget)
        self.assertEqual(before["admitted"], 3)
        self.assertEqual(error.reader_numeric_before, before)
        self.assertEqual(error.reader_numeric_accounting_at_raise["admitted"], 7)
        self.assertEqual(error.reader_numeric_accounting_at_raise["attempted"], 8)
        self.assertEqual(budget.record(), error.reader_numeric_accounting_at_raise)
        self.refuse(self.modified_packet("collision", (
            (("dataset", "examples", 0, "x", 0), {"n": "2", "d": "4"}),)),
            "reader_fraction_canonical")
        self.refuse(self.modified_packet("collision", (
            (("dataset", "examples", 2, "label"), True),)), "reader_small_integer")
        self.refuse((b'{"a":1,"a":2}', b"{}", b"{}"), "reader_json_duplicate_key")
        self.refuse((b'{"n":1.5}', b"{}", b"{}"), "reader_json_float")
        with self.assertRaises(UnicodeDecodeError) as caught:
            verify_field_bytes(b"\xff", b"{}", b"{}")
        error = caught.exception
        self.assertIsNone(error.reader_numeric_accounting_at_raise)
        self.assertGreater(error.reader_codec_accounting_at_raise["admitted"], 0)
        self.refuse((b" " * 65537, b"{}", b"{}"), "reader_bytes_limit")
        packet = self.modified_packet("collision", (
            (("task", "limits", "document_bytes"), 262144),))
        self.refuse((packet[0], packet[1], b" " * 262145), "reader_bytes_limit")
        self.refuse(self.modified_packet("collision", (
            (("candidate", "target_denominator"), str(1 << 8192)),)), "reader_decimal_range")


if __name__ == "__main__":
    unittest.main()

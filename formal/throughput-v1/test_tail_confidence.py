#!/usr/bin/env python3
"""Independent small-space and evidence-boundary controls for tail arithmetic."""

import copy
from fractions import Fraction as F
from itertools import product
import json
import unittest

import tail_confidence as reader


def fixture(n=1):
    return {
        "schema": reader.SCHEMA, "family_id": "control", "family_alpha": "1/20",
        "sampling_design": "fixed-size-iid-declared", "metrics": [{
            "id": "confirmation-deadline", "alpha": "1/20",
            "maximum_failure_probability": "1/100",
            "event_definition": "One predeclared independent operation misses its frozen deadline.",
            "planned_unit_ids": [f"unit-{i}" for i in range(n)],
            "observations": [{"unit_id": f"unit-{i}", "dependence_group": f"group-{i}",
                              "outcome": "met"} for i in range(n)],
        }],
    }


def frac(value):
    return F(value["numerator"], value["denominator"])


class ArithmeticTests(unittest.TestCase):
    def test_sample_plan_matches_exhaustive_first_crossing(self):
        for limit in [F(1, 2), F(1, 3), F(1, 5), F(3, 4)]:
            for alpha in [F(1, 2), F(1, 4), F(1, 20), F(1, 100)]:
                expected = next(n for n in range(1, 1000) if (1 - limit)**n <= alpha)
                self.assertEqual(reader.zero_failure_sample_size(limit, alpha), expected)

    def test_planning_threshold_is_exact_and_minimal(self):
        for alpha, expected in [(F(1, 20), 299), (F(1, 100), 459), (F(1, 120), 477)]:
            n = reader.zero_failure_sample_size(F(1, 100), alpha)
            self.assertEqual(n, expected)
            self.assertLessEqual(F(99, 100)**n, alpha)
            self.assertGreater(F(99, 100)**(n - 1), alpha)

    def test_reported_brackets_enclose_closed_form_at_n_one(self):
        for alpha in [F(1, 2), F(1, 20), F(1, 2**63), F(2**63 - 1, 2**63)]:
            value = reader.zero_failure_upper(1, alpha)
            self.assertLessEqual(frac(value["lower_grid_endpoint"]), 1 - alpha)
            self.assertGreaterEqual(frac(value["upper_grid_endpoint"]), 1 - alpha)

    def test_brackets_satisfy_exact_root_inequalities_and_nesting(self):
        previous = F(1)
        for n in [1, 2, 10, 100, 299, 459, 477, 1000]:
            value = reader.zero_failure_upper(n, F(1, 20))
            lo, hi = map(frac, (value["lower_grid_endpoint"], value["upper_grid_endpoint"]))
            self.assertLessEqual(hi, previous)
            self.assertEqual(hi - lo, F(1, reader.GRID))
            self.assertGreaterEqual((1 - lo)**n, F(1, 20))
            self.assertLessEqual((1 - hi)**n, F(1, 20))
            previous = hi
        self.assertIsNone(reader.zero_failure_upper(0, F(1, 20)))

    def test_small_bernoulli_enumeration_bounds_false_zero_event_decisions(self):
        # Enumerate individual outcomes rather than calling the implementation's
        # zero-event formula; a declared limit is false for every tested p>limit.
        for n in range(1, 9):
            for limit in [F(1, 4), F(1, 2)]:
                alpha = F(1, 4)
                if not reader.at_limit(n, limit, alpha):
                    continue
                for p in [limit + (1 - limit) / 4, limit + (1 - limit) / 2]:
                    false_acceptance = F(0)
                    for bits in product((0, 1), repeat=n):
                        probability = F(1)
                        for failed in bits:
                            probability *= p if failed else 1 - p
                        if not any(bits):
                            false_acceptance += probability
                    self.assertLessEqual(false_acceptance, alpha)

    def test_numeric_domain_and_explicit_planning_limit(self):
        for value in [True, 0.05, "NaN", "1/0", "0/1", "1/1", "-1/2", "1/18446744073709551617"]:
            with self.assertRaises(ValueError):
                reader.probability(value)
        for n in [True, -1, 1.0, reader.MAX_TRIALS + 1]:
            with self.assertRaises(ValueError):
                reader.zero_failure_upper(n, F(1, 20))
        self.assertIsNone(reader.zero_failure_sample_size(F(1, 10**6), F(1, 20)))


class EvidenceTests(unittest.TestCase):
    def test_100_zero_failures_do_not_establish_one_percent_tail(self):
        value = reader.summarize(fixture(100))["metrics"][0]
        self.assertFalse(value["conditional_limit_met_by_exact_calculation"])
        lo = frac(value["conditional_zero_failure_upper_bound"]["lower_grid_endpoint"])
        self.assertGreater(lo, F(29, 1000))
        self.assertEqual(value["zero_failure_required_fixed_sample_size"], 299)

    def test_conditional_math_never_authenticates_observations_or_release(self):
        value = reader.summarize(fixture(299))
        self.assertTrue(value["metrics"][0]["conditional_limit_met_by_exact_calculation"])
        self.assertFalse(value["metrics"][0]["independence_verified"])
        self.assertFalse(value["metrics"][0]["sampling_plan_authenticated"])
        self.assertEqual(value["qualification"], "HOLD_NO_GO")
        self.assertFalse(value["public_throughput_qualified"])

    def test_missing_unknown_and_failed_attempts_never_become_zero_failures(self):
        for kind, reason in [("missing", "INCOMPLETE_PLANNED_DENOMINATOR"),
                             ("unknown", "UNKNOWN_OUTCOMES"),
                             ("missed", "ZERO_FAILURE_METHOD_INAPPLICABLE")]:
            document = fixture(299)
            observations = document["metrics"][0]["observations"]
            if kind == "missing":
                observations.pop()
            else:
                observations[-1]["outcome"] = kind
            value = reader.summarize(document)["metrics"][0]
            self.assertEqual(value["planned_units"], 299)
            self.assertIn(reason, value["inference_blockers"])
            self.assertIsNone(value["conditional_zero_failure_upper_bound"])
            self.assertIsNone(value["conditional_limit_met_by_exact_calculation"])
            self.assertEqual(value["retained_original_observations"], observations)

    def test_correlated_repetitions_unknown_groups_and_adaptive_stopping_withhold_bounds(self):
        for condition, blocker in [("repeated", "REPEATED_DEPENDENCE_GROUPS"),
                                   ("unknown", "UNKNOWN_DEPENDENCE_GROUPS"),
                                   ("adaptive-stop", "FIXED_IID_DESIGN_NOT_DECLARED"),
                                   ("dependence-unknown", "FIXED_IID_DESIGN_NOT_DECLARED")]:
            document = fixture(3)
            if condition == "repeated":
                for row in document["metrics"][0]["observations"]:
                    row["dependence_group"] = "same-original-session"
            elif condition == "unknown":
                document["metrics"][0]["observations"][0]["dependence_group"] = None
            else:
                document["sampling_design"] = condition
            value = reader.summarize(document)["metrics"][0]
            self.assertIn(blocker, value["inference_blockers"])
            self.assertIsNone(value["conditional_zero_failure_upper_bound"])

    def test_duplicates_and_unplanned_observations_are_rejected(self):
        for mutation in ("planned", "observation", "unplanned", "metric"):
            document = fixture(3)
            metric = document["metrics"][0]
            if mutation == "planned":
                metric["planned_unit_ids"][1] = metric["planned_unit_ids"][0]
            elif mutation == "observation":
                metric["observations"][1] = copy.deepcopy(metric["observations"][0])
            elif mutation == "unplanned":
                metric["observations"][0]["unit_id"] = "unplanned"
            else:
                document["metrics"].append(copy.deepcopy(metric))
            with self.assertRaises(ValueError):
                reader.summarize(document)

    def test_joint_alpha_is_exact_and_never_spent_again_for_another_metric(self):
        document = fixture(477)
        document["metrics"][0]["alpha"] = "1/120"
        for i in range(1, 6):
            metric = copy.deepcopy(document["metrics"][0])
            metric["id"] = f"metric-{i}"
            document["metrics"].append(metric)
        value = reader.summarize(document)
        self.assertEqual(frac(value["allocated_alpha"]), F(1, 20))
        self.assertEqual(frac(value["unallocated_alpha"]), 0)
        document["metrics"][0]["alpha"] = "1/119"
        with self.assertRaisesRegex(ValueError, "FAMILY_ALPHA_OVERSUBSCRIBED"):
            reader.summarize(document)

    def test_empty_plan_retains_unknown_and_json_duplicate_fields_are_invalid(self):
        value = reader.summarize(fixture(0))["metrics"][0]
        self.assertIsNone(value["conditional_zero_failure_upper_bound"])
        self.assertIn("NO_PLANNED_UNITS", value["inference_blockers"])
        with self.assertRaisesRegex(ValueError, "DUPLICATE_JSON_KEY"):
            json.loads('{"alpha":"1/20","alpha":"1/10"}', object_pairs_hook=reader.unique)


if __name__ == "__main__":
    unittest.main()

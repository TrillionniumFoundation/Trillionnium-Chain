from fractions import Fraction as F
import itertools
import unittest

from diagnose_retained_smollm_scores import constant_offset_ceiling, exact_auc


class RetainedScoreDiagnosisTests(unittest.TestCase):
    def test_threshold_ceiling_matches_independent_exhaustive_half_integer_grid(self):
        for size in range(1, 6):
            for margins in itertools.product((-1, 0, 1), repeat=size):
                for labels in itertools.product((False, True), repeat=size):
                    brute = max(sum((F(m) > F(t, 2)) == y for m, y in zip(margins, labels))
                                for t in range(-4, 5))
                    self.assertEqual(constant_offset_ceiling(list(margins), labels)["maximum_correct"], brute)

    def test_auc_ties_and_direction(self):
        self.assertEqual(exact_auc([0, 0], [False, True]), F(1, 2))
        self.assertEqual(exact_auc([-1, 1], [False, True]), 1)
        self.assertEqual(exact_auc([1, -1], [False, True]), 0)
        with self.assertRaisesRegex(ValueError, "BOTH_LABELS"):
            exact_auc([1, 2], [True, True])

    def test_constant_offset_is_not_a_fitted_candidate(self):
        result = constant_offset_ceiling([-4, -3, -2, -1], [False, False, True, True])
        self.assertEqual(result["maximum_correct"], 4)
        self.assertTrue(result["optimized_on_evaluation_labels"])
        self.assertFalse(result["deployable_calibration"])


if __name__ == "__main__":
    unittest.main()

"""Exact review eligibility lottery checks."""
from copy import deepcopy
import unittest

from review_rotation import solve
from review_rotation_check import MASKS, verify


def full(choices):
    return {v for v in MASKS if any(v & m == m for m in choices)}


class ReviewLottery(unittest.TestCase):
    def case(self, masks):
        result = solve(tuple(masks))
        verify(result, full(masks))
        return result

    def test_none_needed(self):
        v = self.case([0])
        self.assertEqual((v["worst"], v["adaptive"]), ("0", 0))

    def test_not_possible(self):
        with self.assertRaises(ValueError):
            solve([])

    def test_always_funded(self):
        v = self.case([52])
        self.assertEqual((v["worst"], v["optional"], v["mandatory"]), ("1", "0", 52))

    def test_fixed_task_and_adaptive_task_differ(self):
        v = self.case([50, 52, 69, 76])
        self.assertEqual((v["worst"], v["uniform"], v["adaptive"]), ("1/2", "3/4", 1))

    def test_finite_cap(self):
        self.assertEqual(self.case([52, 69, 76])["mandatory"], 4)
        v = self.case([52, 69, 76, 114])
        self.assertEqual((v["worst"], v["mean_count"]), ("2/3", "10/3"))

    def test_mandatory_set_can_change(self):
        a = self.case([61, 117, 124])
        b = self.case([61, 95, 117, 124])
        self.assertNotEqual(a["mandatory"], b["mandatory"])
        self.assertEqual((a["optional"], b["optional"]), ("2/3", "3/4"))
        self.assertEqual(a["worst"], b["worst"])

    def test_every_task_cover(self):
        v = self.case([1 << i for i in range(7)])
        self.assertEqual(v["marginal"], ["1/7"]*7)

    def test_triangle(self):
        v = self.case([3, 5, 6])
        self.assertEqual(v["worst"], "2/3")

    def test_bad_lists(self):
        for bad in [[1, 1], [-1], [128], [True]]:
            with self.assertRaises(ValueError):
                solve(bad)

    def test_corrupt_certificate(self):
        choices = [52, 69, 76, 114]
        original = self.case(choices)
        for key, value in [
            ("weights", [[52, "1/2"], [52, "1/2"]]),
            ("lower", [[0, "1"]]), ("lower", [[8, "1"]]),
            ("weights", [[52, "2/6"], [69, "1/3"], [114, "1/3"]]),
            ("mandatory", 1), ("marginal", ["0"]*7), ("adaptive", 0),
            ("uniform", "1/2"), ("mean_count", "3"), ("worst", "1/3")
        ]:
            row = deepcopy(original)
            row[key] = value
            with self.assertRaises(ValueError):
                verify(row, full(choices))

    def test_missing_column(self):
        choices = [52, 69, 76]
        with self.assertRaises(ValueError):
            verify(solve(choices), full(choices+[114]))

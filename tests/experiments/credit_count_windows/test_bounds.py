"""Independent small-instance minima and cross-check of the 80-block receipts."""
import itertools
import json
import unittest

from bounds import exact, min_items, pack, range_bound
from evaluate import HERE, evaluate


def direct(w, p, q, size):
    n = len(w)
    fixed = variable = whole = n
    for marks in itertools.product((0, 1), repeat=n):
        count = sum(marks)
        def enough(start, stop):
            return q*sum(w[t] for t in range(start, stop) if marks[t]) >= p*sum(w[start:stop])
        if count < whole and enough(0, n):
            whole = count
        if count >= fixed and count >= variable:
            continue
        if all(enough(t, t+size) for t in range(n-size+1)):
            fixed = min(fixed, count)
            if all(enough(t, end) for t in range(n) for end in range(t+size+1, n+1)):
                variable = min(variable, count)
    return whole, fixed, variable


class CountBounds(unittest.TestCase):
    def test_finite(self):
        checks = 0
        for n in range(1, 7):
            for w in itertools.product((2, 5), repeat=n):
                for p, q in ((0, 1), (1, 3), (1, 2), (2, 3), (1, 1)):
                    for size in range(1, n+1):
                        whole, fixed, variable = direct(w, p, q, size)
                        self.assertEqual(min_items(w, p, q), whole)
                        self.assertLessEqual(range_bound(w, p, q), whole)
                        for flag, truth in ((False, fixed), (True, variable)):
                            self.assertLessEqual(pack(w, p, q, size, flag), truth)
                            self.assertEqual(exact(w, p, q, size, flag)[0], truth)
                        checks += 1
        self.assertEqual(checks, 3210)

    def test_rounding_and_partial_window(self):
        self.assertEqual(min_items([5, 5, 5], 1, 2), 2)
        self.assertEqual(exact([2]*80, 2, 3, 6, False)[0], 52)
        self.assertEqual(exact([2]*80, 2, 3, 6, True)[0], 60)
        self.assertEqual(min_items([2]*80, 2, 3), 54)

    def test_equality_and_scale(self):
        w = [2, 3, 7, 1, 9, 4, 12, 2]
        for a in (True, False):
            self.assertEqual(exact(w, 7, 11, 3, a),
                             exact([v*2**430 for v in w], 21, 33, 3, a))

    def test_reject(self):
        for args in [([], 1, 2, 2, 0), ([1, 2], 2, 1, 1, False), ([0], 1, 1, 1, True),
                     ([True], 1, 1, 1, False), ([1]*20, 1, 2, 9, True), ([3], 1, 2, 2, True),
                     ([3], 1, 2, 1, None), ([1], True, 2, 1, True), ([1], 1, 0, 1, False)]:
            with self.assertRaises(ValueError):
                exact(*args)

    def test_scenarios(self):
        x = evaluate()
        self.assertEqual(x, json.loads((HERE/"results.json").read_bytes()))
        self.assertEqual(len(x["conditional_results"]), 27)
        self.assertIsNone(x["native_qualified_share"])
        self.assertIsNone(x["probability_bound"])


if __name__ == "__main__":
    unittest.main()

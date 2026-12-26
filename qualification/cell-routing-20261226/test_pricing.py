from copy import deepcopy
from fractions import Fraction as F
import os
from pathlib import Path
import unittest

from pricing import PANELS, bounds, certify, compute, counts, read


class Prices(unittest.TestCase):
    def setUp(self):
        self.folder = Path(os.environ["PUBLIC_DISPATCH"])

    def test_exact(self):
        z = compute(self.folder)
        self.assertFalse(z["settlement_eligible"])
        self.assertEqual(z["source"]["worst"], "11/21850")
        self.assertEqual(z["role"]["worst"], "-34/345")
        self.assertTrue(z["role"]["uniform_strict_possible"])
        for k in ("source", "role"):
            self.assertFalse(z[k]["predeclared_pass"])
            a = [[F(c, n) for c in row]
                 for row, (_, _, n, _, _) in zip(z[k]["delta"], PANELS, strict=True)]
            x = list(map(F, z[k]["tariff"]))
            y = list(map(F, z[k]["mixture"]))
            v = F(z[k]["worst"])
            certify(a, x, y, v)
            with self.assertRaises(ValueError):
                certify(a, x, y, v+F(1, 10**12))
            with self.assertRaises(ValueError):
                certify(a, x[::-1], y[::-1], v)

    def test_degenerate(self):
        for a, v in (([[1, 0], [0, 1]], "1/2"),
                     ([[0, 0, 0]]*4, "0"), ([[-5, -1, 1]], "-5"),
                     ([[0], [-4], [2]], "2")):
            self.assertEqual(bounds(a)["worst"], v)

    def test_counts(self):
        panel = read(self.folder, "dispatch_results")["retail"]["o4"]
        for mutate in (lambda z: z.update(lost=True), lambda z: z.update(wrong_tool=-1),
                       lambda z: z["task_counts"].reverse(),
                       lambda z: z["task_counts"][0].__setitem__(1, 0),
                       lambda z: z.update(tools=z["tools"]+1),
                       lambda z: z.update(gained=z["gained"]+1)):
            r = deepcopy(panel["source"])
            mutate(r)
            with self.assertRaises(ValueError):
                counts(r, panel["fixed"]["pool"], 1207, 23)

    def test_threshold(self):
        rows = compute(self.folder)["role"]["delta"]
        ratio = max(F(a+c, -b) for a, b, c in rows)
        self.assertEqual(ratio, F(23, 17))
        self.assertTrue(all(a+c+2*b < 0 for a, b, c in rows))
        self.assertEqual(max(a+c+ratio*b for a, b, c in rows), 0)


if __name__ == "__main__":
    unittest.main()

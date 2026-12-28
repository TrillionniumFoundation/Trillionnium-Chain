from fractions import Fraction
import json
import unittest

from certify import HERE, bounds, build, dp, excess, price, train
from demand import SIZES, spans
from score import actual, evaluate, stats


class TestCorners(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fitted = build()
        cls.plans = cls.fitted["plans"]
        cls.training = train()

    def test_reproduce(self):
        frozen = json.loads((HERE/"certificates.json").read_bytes())
        self.assertEqual(frozen, json.loads(json.dumps(self.fitted)))

    def test_all_integer_counts(self):
        for d in range(1, 5):
            sheet = bounds(self.training, [d])
            for n in range(1, 17):
                for k in ("point", "mixed"):
                    c1, c16 = (sheet[k, m, d] for m in (1, 16))
                    prices = {e: ((16-n)*c1[e] + (n-1)*c16[e]) // 15 for e in c1}
                    for name in ("shared", f"d{d}"):
                        row = self.fitted["certificates"][name]
                        self.assertLessEqual(Fraction(price(prices, row["ends"]), dp(prices)[0])-1,
                                             Fraction(*row["excess"]))

    def test_small_grid_mixtures(self):
        for d in (1, 4):
            c = bounds(self.training, [d])
            for m in (1, 16):
                a, b = c["point", m, d], c["mixed", m, d]
                for part in range(11):
                    mix = {e: a[e]*part + b[e]*(10-part) for e in a}
                    row = self.fitted["certificates"]["shared"]
                    self.assertLessEqual(excess({"mix": mix}, tuple(row["ends"]))["mix"],
                                         Fraction(*row["excess"]))

    def test_publication_is_shared(self):
        rows = [[0, 64, 0] for _ in spans()]
        self.assertEqual(actual(rows, 16, 2), actual(rows, 1, 2))
        self.assertEqual(actual(rows, 16, 2)[0, 1], 64*2*10597)

    def test_each_reader_can_miss(self):
        rows = [[1024, 64, 1024] for _ in spans()]
        self.assertEqual(actual(rows, 16, 1)[0, 1],
                         64*10597 + 1024*(7257 + 358 + SIZES[0]))
        with self.assertRaises(ValueError):
            actual(rows, 1, 1)

    def test_inadmissible_cut(self):
        with self.assertRaises(ValueError):
            price(bounds(self.training, [1])["point", 1, 1], (48,))

    def test_coverage(self):
        data = json.loads((HERE/"fanout.json").read_bytes())
        m = evaluate(data)
        self.assertEqual(len(m), 72)
        self.assertEqual(len(stats(m)), 4)
        data["observations"][1][3][1][0][1] += 1
        with self.assertRaises(ValueError):
            evaluate(data)


if __name__ == "__main__":
    unittest.main()

from math import exp, factorial, fsum
import unittest
from fill import stats, upper_tail


class Queue(unittest.TestCase):
    def test_no_group(self):
        self.assertEqual(stats(10, 1, 0.2), (1, 1.0, 0.0, 0.0))
        self.assertEqual(stats(10, 16, 0), (1, 0.0, 0.0, 0.0))

    def test_pair(self):
        expected = 1 - exp(-1)
        mean, full, head, wait = stats(2, 2, 0.5)
        self.assertAlmostEqual(full, expected)
        self.assertAlmostEqual(mean, 1+expected)
        self.assertAlmostEqual(head, expected/2)
        self.assertAlmostEqual(wait, head/mean)

    def test_saturated(self):
        for k in range(2, 17):
            mean, full, head, wait = stats(5000, k, 1)
            self.assertEqual((mean, full), (k, 1))
            self.assertAlmostEqual(head, (k-1)/5000)
            self.assertAlmostEqual(wait, head/2)

    def test_poisson(self):
        for cutoff in range(1,16):
            for x in [0.1, 1, 5, 10, 20]:
                actual = upper_tail(cutoff, x)
                expected = exp(-x) * fsum(x**k/factorial(k) for k in range(cutoff,130))
                self.assertLess(abs(actual/expected - 1), 5e-14)

    def test_occupancy(self):
        # Condition directly on the Poisson count at cutoff. With j arrivals
        # below the cap, each extra arrival waits half the horizon on average.
        # With j at or above cap, the (k-1)th order statistic has mean
        # (k-1) T / (j+1). Conditional on that time, earlier arrivals are uniform.
        for k in (2, 4, 8, 16):
            for rate in (1, 10, 100, 500):
                t = 0.1
                served = total = 0
                p = exp(-rate*t)
                for j in range(200):
                    served += p * min(k, 1+j)
                    total += p*t*(1 + j/2 if j < k-1 else (k-1)*k/(2*(j+1)))
                    p *= rate*t/(j+1)
                mean, _, _, wait = stats(rate, k, t)
                self.assertAlmostEqual(mean, served)
                self.assertAlmostEqual(wait, total/served)

    def test_invalid(self):
        for args in [(0, 4, 1), (1, 17, 0), (1, 4, -1), (1, 4, float("nan"))]:
            with self.assertRaises(ValueError):
                stats(*args)


if __name__ == "__main__":
    unittest.main()

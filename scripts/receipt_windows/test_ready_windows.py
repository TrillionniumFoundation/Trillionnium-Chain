"""Small complete comparisons with independent integer enumeration."""
import itertools
import unittest

from ready_windows import Inconsistent, Sample, Window, kth_ready, ready_bounds


class ReadyWindows(unittest.TestCase):
    def test_one_interval(self):
        q = Sample(100, 14, 17, 110)
        self.assertEqual(ready_bounds([q], 0), [Window(103, 110)])
        self.assertEqual(ready_bounds([q], 500_000), [Window(101, 110)])

    def test_relative_to_one_clock(self):
        t = 10**24
        q = [Sample(0, t, t+2, 100), Sample(26, t+10, t+11, 30)]
        self.assertEqual(ready_bounds(q, 0), [Window(18, 21), Window(27, 30)])
        self.assertEqual(ready_bounds(q[::-1], 0), ready_bounds(q, 0)[::-1])

    def test_interleaved_support(self):
        q = [Sample(100, 20, 30, 200), Sample(137, 24, 28, 141)]
        self.assertEqual(ready_bounds(q, 0), [Window(143, 143), Window(141, 141)])

    def test_independent_grid(self):
        # Steps of 2 give integral difference bounds even at +/- 50 percent.
        # Every extremal potential then has an integer representative.
        grid = list(itertools.combinations_with_replacement(range(5), 2))
        triples = list(itertools.product(range(5), repeat=3))
        checked = 0
        for drift, least, most in [(0, 2, 2), (500_000, 1, 3)]:
            candidates = [p for p in triples if all(
                least <= y-x <= most for x, y in zip(p, p[1:]))]
            for ranges in itertools.product(grid, repeat=3):
                samples = [Sample(a, 2*i, 2*i, b) for i, (a, b) in enumerate(ranges)]
                fits = [p for p in candidates if all(
                    a <= x <= b for (a, b), x in zip(ranges, p))]
                if fits:
                    out = ready_bounds(samples, drift)
                    self.assertEqual(out, [Window(min(col), max(col)) for col in zip(*fits)])
                    self.assertIn(tuple(q.lower for q in out), fits)
                    self.assertIn(tuple(q.upper for q in out), fits)
                else:
                    with self.assertRaises(Inconsistent):
                        ready_bounds(samples, drift)
                checked += 1
        self.assertEqual(checked, 6750)

    def test_kth(self):
        grid = list(itertools.combinations_with_replacement(range(4), 2))
        for pairs in itertools.product(grid, repeat=3):
            intervals = [Window(a, b) for a, b in pairs]
            ranked = [sorted(x) for x in itertools.product(*(range(a, b+1) for a, b in pairs))]
            for k in (1, 2, 3):
                values = [x[k-1] for x in ranked]
                self.assertEqual(kth_ready(intervals, k), Window(min(values), max(values)))


if __name__ == "__main__":
    unittest.main()

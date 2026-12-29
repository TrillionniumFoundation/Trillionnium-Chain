"""Positive examples and independent finite checks of deadline and lane count."""
from itertools import combinations, product
from pathlib import Path
from random import Random
import runpy
import unittest

solve = runpy.run_path(str(Path(__file__).with_name("bounded_roles.py")))["bounded_roles"]
SECOND = 10**9


def score(size, fee, lanes, plan):
    counts = [sum(m >> j & 1 for m in plan) for j in range(len(lanes))]
    times = [d+((size*n+fee)*SECOND+r-1)//r if n else 0
             for (r, d), n in zip(lanes, counts)]
    return max(times), sum(n > 0 for n in counts)


def independent_support(time, size, fee, lanes, rows):
    # Evaluate every capacity cut, independently of residual flow or greedy choices.
    n = len(lanes)
    cap = [sum(d+((size*k+fee)*SECOND+r-1)//r <= time for k in range(1, len(rows)+1))
           for r, d in lanes]
    supply = [0]
    for c in cap:
        supply += [t+c for t in supply]
    forced = [sum(max(0, q-(mask & ~cut).bit_count()) for mask, q in rows)
              for cut in range(1 << n)]
    feasible = [s.bit_count() for s in range(1 << n)
                if all(supply[s & cut] >= d for cut, d in enumerate(forced))]
    return min(feasible, default=None)


class TestBounds(unittest.TestCase):
    def test_all_pairs(self):
        lanes = [(SECOND, 4), (700000003, 1), (1250000007, 11)]
        choices = {}
        for mask in range(8):
            for q in range(mask.bit_count()+1):
                available = [1 << i for i in range(3) if mask >> i & 1]
                choices[mask, q] = [sum(x) for x in combinations(available, q)]
        for a, b in product(choices, repeat=2):
            plans = list(product(choices[a], choices[b]))
            optimum = min(score(17, 78, lanes, plan) for plan in plans)
            (time, plan), proof = solve(17, 78, lanes, (a, b))
            self.assertIn(tuple(plan), plans)
            self.assertEqual((time, proof["lower"]), optimum)
            self.assertEqual(score(17, 78, lanes, plan), optimum)
            self.assertTrue(proof["certified"])

    def test_nested_at_global_time(self):
        # A single mandatory delayed lane fixes the 30 ns global deadline.
        # At that time the first 24 lanes can each carry one share, the last four 30.
        lanes = [(300000000, 0)]*24 + [(1270000000, 0)]*4 + [(SECOND, 21)]
        rows = [((1 << 28)-1, 2)]*60 + [(1 << 28, 1)]
        (time, plan), proof = solve(1, 8, lanes, rows)
        self.assertEqual(time, 30)
        self.assertEqual(score(1, 8, lanes, plan), (30, 5))
        self.assertEqual((proof["baseline_roles"], proof["lower"], proof["upper"]), (29, 5, 5))
        self.assertEqual(proof["control_bytes"], 40)
        self.assertEqual(proof["components"][0]["method"], "nested")

    def test_many_components(self):
        lanes = [(SECOND, 0)]*63 + [(SECOND, 1)]
        rows = [((1 << i) | (1 << (42+i//2)), 1) for i in range(42)] + [(1 << 63, 1)]
        (time, plan), proof = solve(1, 8, lanes, rows, exact_limit=0)
        self.assertEqual(time, 10)
        self.assertEqual(score(1, 8, lanes, plan), (10, 22))
        self.assertEqual((proof["baseline_roles"], proof["lower"], proof["upper"]), (43, 22, 22))
        self.assertTrue(proof["certified"])

    def test_open_gap_with_separate_witness(self):
        # Every mask contains two even and two odd lanes.
        lanes = [(SECOND, 0)]*12 + [(SECOND, 3)]
        rows = [(sum(1 << ((i+d) % 12) for d in (0, 1, 2, 5)), 2) for i in range(12)]
        rows += [(1 << 12, 1)]
        (time, plan), proof = solve(1, 8, lanes, rows)
        self.assertEqual((proof["baseline_roles"], proof["lower"], proof["upper"]), (11, 7, 9))
        self.assertFalse(proof["certified"])
        self.assertEqual((time, 9), score(1, 8, lanes, plan))
        witness = [mask & 0x1555 for mask, _ in rows]
        self.assertTrue(all(m.bit_count() == q for m, (_, q) in zip(witness, rows)))
        self.assertEqual(score(1, 8, lanes, witness), (12, 7))

    def test_optional_enumeration_and_cuts(self):
        examples = [
            ([(1, 3), (3, 1), (1, 3), (3, 2), (3, 1)],
             [(14, 2), (26, 2), (18, 2), (21, 2)]),
            ([(3, 1), (3, 1), (2, 1), (1, 1), (2, 2), (2, 3)],
             [(26, 2), (42, 1), (60, 2), (59, 1), (11, 1), (39, 1), (44, 2), (36, 1), (20, 1)])]
        for i, (rates, rows) in enumerate(examples):
            lanes = [(r*SECOND, d) for r, d in rates]
            (t, plan), proof = solve(1, 1, lanes, rows)
            self.assertTrue(proof["certified"])
            self.assertIsNone(independent_support(t-1, 1, 1, lanes, rows))
            self.assertEqual(independent_support(t, 1, 1, lanes, rows), proof["lower"])
            self.assertEqual(score(1, 1, lanes, plan), (t, proof["lower"]))
            details = proof["components"][0]
            if i:
                self.assertEqual(details["method"], "small_exact")
                self.assertEqual(details["subset_checks"], 20)
            else:
                self.assertEqual((details["capacity_bound"], details["dual_bound"]), (3, 4))

    def test_mixed_capacity_bounds(self):
        random = Random(107)
        for n in range(4, 8):
            for _ in range(32):
                lanes = [(random.randrange(1, 5)*SECOND, random.randrange(4)) for _ in range(n)]
                masks = [random.randrange(1, 1 << n) for _ in range(8)]
                rows = [(m, random.randint(1, min(2, m.bit_count()))) for m in masks]
                (t, plan), info = solve(2, 3, lanes, rows, exact_limit=0)
                optimum = independent_support(t, 2, 3, lanes, rows)
                self.assertTrue(info["lower"] <= optimum <= info["upper"])
                self.assertEqual(score(2, 3, lanes, plan), (t, info["upper"]))
                (time, _), exact = solve(2, 3, lanes, rows)
                self.assertTrue(exact["certified"])
                self.assertEqual((time, exact["upper"]), (t, optimum))

    def test_cache_and_coverage(self):
        lanes = [(SECOND, 0)]*3
        self.assertEqual(solve(3, 0, lanes, [(7, 0)])[0], (0, [0]))
        self.assertIsNone(solve(3, 0, lanes, [(1, 2)])[0])


if __name__ == "__main__":
    unittest.main()

"""Exact small checks and fixed archive identity. No timing thresholds."""

from fractions import Fraction
from hashlib import sha256
import json
from random import Random
import unittest

from cohort import MASK, STEPS, stream
from reference import count
from robust import choose, frontier, report
from solve import HERE, dp, measure, solve


def brute(data, n):
    for mask in range(1 << (n-1)):
        cuts = tuple(i for i in range(1, n) if mask & (1 << (i-1))) + (n,)
        edges = list(zip((0,) + cuts[:-1], cuts, strict=True))
        if all(edge in data for edge in edges):
            yield (*(sum(data[e][k] for e in edges) for k in (0,1)), len(cuts), cuts)


class Tests(unittest.TestCase):
    def test_trace(self):
        # Update twice while idle. Demand on a change step sees the new data.
        seq = [(2,3), (2,1), (1,1), (1,0), (1,1), (2,0)]
        self.assertEqual(count(1, [seq]), [3,4,2])
        self.assertEqual(count(2, [seq]), [3,1,1])
        self.assertEqual(count(3, [seq]), [6,4,4])

    def test_new_consumer(self):
        self.assertEqual(count(1, [[(1,1), (1,0)]]*2), [4,2,2])

    def test_measured_frames(self):
        self.assertEqual(measure((1,2), (2,1,1), 1), (14514,10597,358,1028))
        self.assertEqual(measure((0,3), (1,1,1), 0), (0,0,358,7756))

    def test_frequency(self):
        for invalid in [(1,1,2),(0,2,1),(True,1,1)]:
            with self.assertRaises(ValueError):
                measure((0,1), invalid, 2)

    def test_shape(self):
        row = list(stream("shift", 0, 5))
        self.assertEqual(len(row), STEPS)
        self.assertEqual(row[0][1], MASK)
        self.assertEqual({q.bit_count() for q, _ in row}, {3})
        self.assertEqual({q.bit_count() for q, _ in stream("shift", 1, 5)}, {1})

    def test_enumerate(self):
        rng = Random(62024)
        for n in range(1, 10):
            for cap in (2, 4, 9):
                data = {(i,j): (rng.randrange(1,13), rng.randrange(1,13))
                        for i in range(n) for j in range(i+1, min(n,i+cap)+1)}
                rows = list(brute(data, n))
                best = min((a,k,z) for a,b,k,z in rows)
                self.assertEqual(dp({k:v[0] for k,v in data.items()}, n), best)
                a0 = best[0]
                b0 = min(b for a,b,k,z in rows)
                checks = [(max(Fraction(a,a0), Fraction(b,b0)), a*b0+b*a0,k,z)
                          for a,b,k,z in rows]
                ratio, _, _, cuts = min(checks)
                selected, loss, _ = choose(data, n)
                self.assertEqual((selected, loss), (cuts, ratio-1))
                pairs = {(a,b) for a,b,_,_ in rows}
                nd = {(a,b) for a,b in pairs if not any(x<=a and y<=b and (x,y)!=(a,b)
                                                          for x,y in pairs)}
                self.assertEqual({(a,b) for a,b,_,_ in frontier(data,n)[-1]}, nd)

    def test_no_cover(self):
        with self.assertRaises(ValueError):
            dp({}, 2)
        with self.assertRaises(ValueError):
            frontier({}, 2)

    def test_archive(self):
        raw = (HERE / "counts.json").read_bytes()
        self.assertEqual(sha256(raw).hexdigest(), "be879f3b0ccc5ee8474d61270ba79654956f1bc095edf2d5b64eb7c84d1758f7")
        obs = json.loads(raw)
        self.assertIn("T4", obs["model"])
        self.assertGreater(obs["max_allocated"], 0)
        self.assertEqual(len(solve(obs)), 16)
        self.assertEqual(len(report(obs)), 4)


if __name__ == "__main__":
    unittest.main()

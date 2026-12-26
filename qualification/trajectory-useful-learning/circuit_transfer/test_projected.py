from fractions import Fraction
from random import Random
import json
import unittest

from projected_equations import HERE, Q, cases, positive, system, reconstruction, exact, decode_moments
from projected_witness import pack, unpack, LEVELS, extra, certified


class Projected(unittest.TestCase):
    def test_psd_precondition(self):
        self.assertTrue(positive([[2, -1], [-1, 2]]))
        self.assertFalse(positive([[1, 1], [1, 1]]))
        self.assertFalse(positive([[1, 2], [2, 1]]))
        self.assertFalse(positive([[2, -1], [0, 2]]))

    def test_pack(self):
        for level in LEVELS:
            bound = (1 << level)//2
            c = [[-bound, 0, bound], [0, 0, -bound]]
            b = pack(c, level)
            self.assertEqual(unpack(b, level, 2, 3), c)
            self.assertRaises(ValueError, unpack, b+b"\x00", level, 2, 3)
            self.assertRaises(ValueError, pack, [[bound+1]], level)
        self.assertRaises(ValueError, unpack, b"\xff", 4, 1, 1)
        self.assertRaises(ValueError, decode_moments, "AA==", 15)

    def test_exact_ties(self):
        a = [[Q*2]]
        b = [[1, 3, -1, -3]]
        c = [[8, -8, -8, 8]]
        ok = certified(a, b, Q, [[0, 2, 0, -2]], pack(c, 4), 4)
        self.assertTrue(all(ok))
        self.assertEqual(certified(a, b, Q, [[1, 1, -1, -1]], pack([[-v for v in c[0]]], 4), 4),
                         [False]*4)

    def test_integer_implication(self):
        rng = Random(352)
        checks = 0
        for _ in range(100):
            # M=delta I + xx^T. Try both the true rounding and a different value.
            x = [rng.randrange(-6, 7) for _ in range(3)]
            delta = rng.randrange(1, 40)
            a = [[s*t+delta*(i == j) for j, t in enumerate(x)] for i, s in enumerate(x)]
            b = [[rng.randrange(-12, 13)] for _ in x]
            _, sol = exact(a, b)
            q = [[round(v[0]*Q)] for v in sol]
            for level in (0, 4, 16):
                data = pack(extra(sol, q, level), level)
                checks += int(certified(a, b, delta, q, data, level)[0])
                q[1][0] += 1
                self.assertFalse(certified(a, b, delta, q, data, level)[0])
                q[1][0] -= 1
        self.assertGreater(checks, 100)

    def test_replay_case(self):
        name, z, groups, width, actual = next(cases())
        a, b, floor = system(z, groups, width)
        det, sol = exact(a, b)
        q, digest = reconstruction(sol, det, actual)
        published = json.loads((HERE/"projected_audit.json").read_bytes())
        self.assertEqual(digest, published["cases"][name]["q24"])
        data = pack(extra(sol, q, 16), 16)
        self.assertTrue(all(certified(a, b, floor, q, data, 16)))
        self.assertRaises(ValueError, reconstruction, sol, det, dict(actual, det_bits=2))

import unittest
from unittest.mock import patch

from projected_equations import Q, cases, system, exact, reconstruction
from projected_local import integral, check


class Local(unittest.TestCase):
    def test_fallback(self):
        a, b = [[2*Q]], [[7,3,-1,-9]]
        q = [[4, 2, 0, -4]]
        self.assertEqual(integral(a, b), q)
        self.assertEqual(check(a, b, Q, q, 16), (True, False))
        with patch("projected_local.cholesky", return_value=[[float("nan")]*4]):
            self.assertEqual(check(a, b, Q, q, 16), (True, True))
        self.assertEqual(check(a, b, Q, [[4, 2, -1, -4]], 16), (False, True))

    def test_exact_and_proposals(self):
        for label, z, parts, width, ans in cases():
            a, b, delta = system(z, parts, width)
            det, x = exact(a, b)
            q, _ = reconstruction(x, det, ans)
            self.assertEqual(integral(a, b), q, label)
            for level in (16, 24):
                self.assertTrue(check(a, b, delta, q, level)[0], label)
            q[0][0] += 1
            self.assertFalse(check(a, b, delta, q, 16)[0], label)

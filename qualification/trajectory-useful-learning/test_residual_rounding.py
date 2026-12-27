from fractions import Fraction as Q
import unittest
from residual_rounding import radius,gamma,dot_error,U,ETA


class Round(unittest.TestCase):
    def test_depth(self):
        self.assertGreater(gamma(385),(1+U)**385-1)
        self.assertGreater(dot_error(384,4,0,0),4*768*ETA)
        for n in (0,2**24,False,4.):
            with self.assertRaises(ValueError):
                gamma(n)

    def test_range(self):
        self.assertLess(radius(16,16),Q(9,100))
        self.assertGreater(radius(16,16),Q(8,100))
        self.assertGreater(radius(18,18),radius(16,16))
        for bad in (True,1.0,-1,1025):
            with self.assertRaises(ValueError):
                radius(bad,1)

    def test_zero_absolute_floor(self):
        self.assertGreater(radius(0,0,x=0,w=0,c=0),0)
        self.assertLess(radius(0,0,x=0,w=0,c=0),Q(1,10**38))

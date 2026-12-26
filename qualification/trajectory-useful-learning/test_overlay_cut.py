from fractions import Fraction
from itertools import product
import unittest
from overlay_cut import threshold,ceiling,leave_one,fires


class TestOverlay(unittest.TestCase):
    def test_rank(self):
        for n in range(1,7):
            for scores in product(range(3),repeat=n):
                for q in [Fraction(0),Fraction(1,5),Fraction(1,2),Fraction(9,10)]:
                    a,b = leave_one(scores,q)
                    self.assertLessEqual(a,b)
                    if len(set(scores))==n:
                        self.assertEqual(a,b)
        self.assertIsNone(threshold([1,2,3],Fraction(1,100)))
        self.assertFalse(fires(4,4))

    def test_tied_oracle(self):
        for scores in product(range(3),repeat=6):
            risk = scores[:3]
            hits = scores[3:]
            for m in range(5):
                got = ceiling(risk,hits,m)
                trials = [(sum(x>t for x in risk),sum(x>t for x in hits)) for t in range(-1,4)]
                self.assertLessEqual(got["lost"],m)
                self.assertEqual(got["hits"],max(b for a,b in trials if a<=m))
                self.assertIn((got["lost"],got["hits"]),trials)

    def test_empty_and_invalid(self):
        self.assertIsNone(threshold([],Fraction(1,2)))
        self.assertEqual(ceiling([],[],0)["hits"],0)
        for value in [True,None,"0",float("nan"),float("inf")]:
            with self.assertRaises(ValueError):
                threshold([value],Fraction(1,4))
        with self.assertRaises(ValueError):
            ceiling([1],[2],-1)
        with self.assertRaises(ValueError):
            threshold([1],1.)

"""Synthetic vertex and boundary tests for fixed-support weights."""
from fractions import Fraction as F
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import unittest

import public_drift as d
import public_drift_bench as bench


class Extremes(unittest.TestCase):
    def test_all_vertices_small_cases(self):
        choices = ((0,0),(-2,1),(0,2),(2,2))
        for n in range(1,6):
            for rows in product(choices,repeat=n):
                for model in d.MODELS:
                    for r in (F(),F(1,3),F(1)):
                        self.assertEqual(bench.fast(rows,model,r),bench.brute(rows,model,r))

    def test_windows(self):
        for values in product((-1,0,1,2),repeat=4):
            for mode in d.MODELS:
                bound = d.coefficients(values,mode)
                for q in map(lambda x:F(x,8),range(9)):
                    lo,hi = bound.limits(q)
                    self.assertEqual(bound.valid(strict=False).contains(q),lo>=0)
                    self.assertEqual(bound.valid(strict=True).contains(q),lo>0)
                    self.assertLessEqual(lo,hi)

    def test_denominator_or_margin_binds(self):
        for mode in d.MODELS:
            for rows in product(((0,0),(0,1),(1,2),(1,1)),repeat=3):
                threshold = d.threshold(rows,mode,F(1,2))
                for r in (F(),F(1,8),F(1,2),F(1)):
                    ratio = d.ratios(rows,mode,r)
                    allowed = not ratio.zero_possible and ratio.defined[0]>=F(1,2)
                    self.assertEqual(threshold.contains(r),allowed)

    def test_singular_endpoints(self):
        rows = [(3,4),(0,0),(0,0),(0,0)]
        for mode in d.MODELS:
            self.assertEqual(d.ratios(rows,mode,1),d.Ratio((F(3,4),F(3,4)),True))
            self.assertEqual(d.threshold(rows,mode,F(3,4)),d.Window(1,False))
            self.assertEqual(d.ratios([(0,0)],mode,1),d.Ratio(None,True))
            self.assertEqual(d.ratios([(3,4)],mode,1),d.Ratio((F(3,4),F(3,4)),False))

    def test_overlap_and_pairing(self):
        x,y = (2,1,-1),(2,1,-1)
        diff = tuple(a-b for a,b in zip(x,y))
        for mode in d.MODELS:
            self.assertEqual(d.coefficients(diff,mode).limits(1),(0,0))
            self.assertLess(d.coefficients(x,mode).limits(1)[0]-d.coefficients(y,mode).limits(1)[1],0)
        a,b = d.Window(F(1,3),True),d.Window(F(1,3),False)
        self.assertEqual(d.both(a,b),b)
        self.assertEqual(d.both(a,d.Window(None,False)),d.Window(None,False))

    def test_real_difference_between_models(self):
        x = (-2,1,1,1,1)
        self.assertGreater(d.coefficients(x,"bounded").limits(F(1,3))[0],0)
        self.assertLess(d.coefficients(x,"concentrated").limits(F(1,3))[0],0)
        # A new group outside the frozen support invalidates either conclusion.
        self.assertGreater(d.coefficients((1,1),"bounded").limits(1)[0],0)
        self.assertLess(d.coefficients((1,1,-9),"bounded").limits(0)[0],0)

    def test_invalid(self):
        for r in (-1,F(7,6),True,0.125):
            self.assertRaises(ValueError,d.radius,r)
        for rows in ((),((1,0),),((0,-1),),((1,True),)):
            self.assertRaises(ValueError,d.ratios,rows,"bounded",1)
        self.assertRaises(ValueError,d.coefficients,[],"bounded")
        self.assertRaises(ValueError,d.coefficients,[1],"unknown")
        self.assertRaises(ValueError,d.Window,None,True)
        self.assertRaises(ValueError,d.Window,0,False)
        self.assertRaises(ValueError,d.threshold,[(1,1)],"bounded",0.75)


class Timing(unittest.TestCase):
    def test_synthetic_receipt(self):
        file = Path(__file__).with_name("public_drift_results.json")
        self.assertEqual(sha256(file.read_bytes()).hexdigest(),
                         "a8619312a455818d70be2e17c76ea0d207f08536a30d769db3fc3f60ff832636")
        receipt = json.loads(file.read_bytes())
        self.assertEqual(receipt["plan"],d.PLAN)
        self.assertTrue(receipt["synthetic_only"])
        self.assertEqual(sha256(file.with_name("public_drift_protocol.md").read_bytes()).hexdigest(),d.PROTOCOL)
        for k,v in receipt["source"].items():
            self.assertEqual(sha256(file.with_name(k).read_bytes()).hexdigest(),v)
        for row in receipt["tests"]:
            self.assertGreater(row["fast_cpu_ns"],0)
            if row["groups"] <= 13:
                replay = bench.trial(row["groups"],row["model"],F(row["radius"]))
                for k in ("total","ratios","possible_zero"):
                    self.assertEqual(replay[k],row[k])


if __name__=="__main__":
    unittest.main()

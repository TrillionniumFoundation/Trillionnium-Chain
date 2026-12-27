"""Test sharp shift distances, exact upper bounds, and the 16 policy certificates."""
from itertools import product
import json
import os
import unittest

from shift_inputs import verified
from shift_value import F,LEVELS,ROOT,drift,problem,radius,review,validate


class Bounds(unittest.TestCase):
    def test_radius_cases(self):
        self.assertEqual(radius([1,1],[2,1])["distance"],None)
        self.assertEqual(radius([1,2],[2,-1])["distance"],"0")
        self.assertEqual(radius([2,3,1],[0,3,5])["distance"],"2/3")
        self.assertEqual(radius([3,1,1],[1,-2,4])["distance"],"1/6")
        with self.assertRaises(ValueError):
            radius([1,0],[0,0])

    def test_small_histograms(self):
        # For fixed integral weights, every grid mass is an attainable shift.
        k = 6
        src = [1,2,3]
        for d in product(range(-2,4),repeat=3):
            out = radius(src,d)
            costs = []
            for a in range(k+1):
                for b in range(k-a+1):
                    t = [a,b,k-a-b]
                    if sum(x*y for x,y in zip(t,d,strict=True))<=0:
                        costs.append(F(sum(abs(x-y) for x,y in zip(src,t,strict=True)),2*k))
            if costs:
                lower = F(out["distance"])
                self.assertLessEqual(lower,min(costs))
                self.assertLess(min(costs)-lower,F(1,k))
            else:
                self.assertIsNone(out["distance"])

    def test_dual(self):
        # Two policies and the parent. A 50/50 combination is best in expectation.
        scope = ((0,4,2),[(0,-1,1),(0,2,-1)],2,2)
        proof = dict(prob=["0","1/2","1/2"],dual=[[0,"1"]])
        rec = validate(scope,proof)
        self.assertEqual((rec["low"],rec["high"],rec["pure"]),("3/2","3/2","0"))
        for bad in (dict(dual=[[1,"-1"]]),dict(dual=[[0,"1"],[0,"1"]]),
                    dict(prob=["0","1","0"]),dict(prob=["1","1","0"])):
            with self.assertRaises(ValueError):
                validate(scope,{**proof,**bad})
        self.assertFalse(validate(scope,{**proof,"dual":[]})["exact"])


class FixedPanel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dataset = verified(os.environ["SHIFT_DATA"])
        cls.proof = json.loads((ROOT/"shift_proof.json").read_bytes())
        cls.result = json.loads((ROOT/"shift_values.json").read_bytes())

    def test_exact(self):
        report = review(self.dataset,self.proof)
        self.assertEqual(report,self.result)
        self.assertEqual(len(report["mixtures"]),16)
        self.assertTrue(all(v["exact"] for v in report["mixtures"].values()))
        self.assertEqual(report["mixtures"]["full_family"]["low"],"97/240")
        self.assertEqual(report["mixtures"]["without_q_family"]["low"],"11075473/1431360")
        for key in LEVELS:
            self.assertEqual(report["mixtures"]["all_"+key]["high"],"0")

    def test_reject_damaged_mixture(self):
        scope = problem(self.dataset,"without_q","family")
        p = self.proof["without_q_family"]
        self.assertFalse(validate(scope,{**p,"dual":[]})["exact"])
        invalid = ["0"]*8
        invalid[7] = "1"
        with self.assertRaises(ValueError):
            validate(scope,{**p,"prob":invalid})

    def test_requests(self):
        s = drift(self.dataset)
        self.assertEqual(s["p63_8_full"]["family"]["distance"],"1/4")
        self.assertEqual(s["p63_8_full"]["request"]["distance"],"97/24000")
        self.assertEqual(s["unit63_8_full"]["request"]["distance"],"2993/96000")


if __name__=="__main__":
    unittest.main()

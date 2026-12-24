"""Synthetic examples only. No historical summaries loaded."""
from fractions import Fraction as F
from itertools import combinations, product
from math import comb
import unittest

import public_outcomes as model


def realizations(bands,n,k):
    for offered in product(*(range(b.minimum,b.maximum+1) for b in bands)):
        if sum(offered)==n:
            for selected in product(*(range(c+1) for c in offered)):
                if sum(selected)==k:
                    yield sum(x*b.increment for x,b in zip(selected,bands))


class Envelope(unittest.TestCase):
    def test_every_split_and_take(self):
        choices = ((0,0),(0,1),(0,2),(1,1),(1,2),(2,2))
        for bounds in product(choices,repeat=3):
            bands = tuple(model.Band(2,l,h,v) for (l,h),v in zip(bounds,(F(-7,3),F(1,3),3)))
            for n in range(sum(b.minimum for b in bands),sum(b.maximum for b in bands)+1):
                for k in range(n+1):
                    scores = [s-F(1,7) for s in realizations(bands,n,k)]
                    report = model.envelope(bands,n,k,baseline=-2,processing=F(1,7))
                    self.assertEqual(report.relative,(min(scores),max(scores)))
                    self.assertEqual(report.absolute,(min(scores)-2,max(scores)-2))
                    self.assertEqual(report,model.envelope(bands[::-1],n,k,baseline=-2,processing=F(1,7)))

    def test_severity_and_unknown_match(self):
        table = (model.Band(1,1,1,2),model.Band(2,0,2,-3),model.Band(3,0,3,-1))
        complete = model.envelope(table,2,2,baseline=0,processing=0)
        self.assertEqual(complete.relative,(-1,1))
        possible = model.envelope(table,2,1,baseline=0,processing=0)
        self.assertEqual(possible.relative,(-3,2))

    def test_exposure_cost_and_baseline(self):
        b = (model.Band(1,1,1,1),)
        self.assertEqual(model.envelope(b,1,0,baseline=-5,processing=2).absolute,(-7,-7))
        self.assertEqual(model.envelope(b,1,1,baseline=-5,processing=0).relative,(1,1))
        self.assertEqual(model.envelope(b,1,1,baseline=-5,processing=2).relative,(-1,-1))
        self.assertRaises(ValueError,model.envelope,b,1,1,baseline=0,processing=None)

    def test_invalid(self):
        for limits in ((True,0,0,0),(2,1,3,1),(1,1,0,1),(1,1,1,0.5)):
            self.assertRaises(ValueError,model.Band,*limits)
        b = (model.Band(1,1,1,-1),)
        for n,k in ((0,0),(2,2),(1,2),(True,0)):
            self.assertRaises(ValueError,model.envelope,b,n,k,baseline=0,processing=0)


class Proportions(unittest.TestCase):
    def test_all_nested_subsets(self):
        levels = (F(),F(1,3),F(2,3),F(1))
        for n in range(6):
            for c in range(n+1):
                for a in range(c+1):
                    for target in (max(1,a),a+2):
                        obj = model.Nested(n,c,a,target)
                        outcomes = {}
                        for k in range(1,n+1):
                            rows = [(sum(i<c for i in ids),sum(i<a for i in ids))
                                    for ids in combinations(range(n),k)]
                            self.assertEqual(obj.limits(k),tuple((min(z),max(z)) for z in zip(*rows)))
                            outcomes[k]=rows
                        for p,r in product(levels,repeat=2):
                            expected = []
                            for condition in (any,all):
                                valid = [k for k,rows in outcomes.items()
                                         if condition(x>=k*p and y>=target*r for x,y in rows)]
                                expected.append((min(valid),max(valid)) if valid else None)
                                if valid:
                                    self.assertEqual(valid,list(range(min(valid),max(valid)+1)))
                            self.assertEqual(obj.windows(p,r),tuple(expected))

    def test_undefined(self):
        for args in ((1,1,1,0),(1,0,1,1),(1,2,0,1)):
            self.assertRaises(ValueError,model.Nested,*args)
        item = model.Nested(1,1,1,1)
        self.assertRaises(ValueError,item.limits,0)
        self.assertRaises(ValueError,item.windows,0,F(4,3))


class Groups(unittest.TestCase):
    def test_same_total_different_group_rate(self):
        def rate(groups):
            return sum(F(sum(g),len(g)) for g in groups)/len(groups)
        self.assertEqual(rate([[1],[0,0,1]]),F(2,3))
        self.assertEqual(rate([[0],[1,1,0]]),F(1,3))

    def test_exact_null_tail_and_dependent_counterexample(self):
        n = 25
        design = model.FixedDesign(n,-1,1,5,F(1,20))
        tail = sum(F(comb(n,k),1<<n) for k in range(n+1)
                   if model.conditional_positive(2*k-n,design))
        self.assertTrue(0<tail<=F(1,100))
        # If all observed units are copies of one fair coin, rejection happens half the time.
        self.assertTrue(model.conditional_positive(n,design))
        self.assertFalse(model.conditional_positive(-n,design))

    def test_missing_design_or_invalid_range(self):
        self.assertIsNone(model.conditional_positive(5,None))
        design = model.FixedDesign(12,-1,1,1,F(1,10))
        self.assertIsNone(model.conditional_positive(None,design))
        self.assertRaises(ValueError,model.conditional_positive,13,design)
        self.assertRaises(ValueError,model.FixedDesign,0,-1,1,1,F(1,10))


if __name__=="__main__":
    unittest.main()

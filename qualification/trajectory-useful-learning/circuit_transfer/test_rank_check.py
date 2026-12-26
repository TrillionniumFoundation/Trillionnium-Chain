from bisect import bisect_right
from fractions import Fraction as F
from itertools import product
from math import comb,prod
import json
import os
from pathlib import Path
import unittest

import rank_overlap as r
import twenty_check as c


class Rank(unittest.TestCase):
    def test_histogram(self):
        neg,grid = r.unit_grid()
        for origin in (True,False):
            scale,values = r.half(origin)
            values = values[:4]
            for n in (2,3,4,5):
                raw = r.histogram(values,n,neg)
                expect = [0]*len(raw)
                for obs in product(range(4),repeat=n):
                    a,b = sorted(obs,reverse=True)[:2]
                    _,x,u = values[a]
                    _,y,v = values[b]
                    if a==b:
                        w = obs.count(a)
                        value = F(x*x)+F(3*x*u,w+1)+F(3*u*u,(w+1)*(w+2))
                    else:
                        value = (x+F(u,2))*(y+F(v,obs.count(b)+1))
                    factor = value/r.UNIT**2
                    k = bisect_right(neg,int(factor*r.BASE))-1
                    self.assertGreaterEqual(k,0)
                    i = k+sum(obs)*r.STEP
                    expect[i] += prod(values[o][0] for o in obs)
                    self.assertLessEqual(F(grid[i],r.BASE),factor*r.RATIO**(sum(obs)*r.STEP))
                self.assertEqual(raw,expect)

    def test_linear_merge(self):
        a = [(0,1),(1,5),(3,2),(6,9)]
        b = [(1,1),(2,2),(3,1),(3,6)]
        self.assertEqual(r.intersection(a,b),sum(min(x,y)*i*j for x,i in a for y,j in b))

    def test_full(self):
        data = json.loads(Path(r.__file__).with_name("rank_overlap.json").read_bytes())
        actual = json.loads(json.dumps(r.compute()))
        self.assertEqual(actual,data)
        self.assertGreater(F(data["beta"]),F(1,20))


class Decision(unittest.TestCase):
    def test_minimum(self):
        for n in (2,3,4):
            for threshold in (1,5,12,21):
                good = sum(prod(comb(8,i) for i in x) for x in product(range(9),repeat=n)
                           if sum(x)-min(x)>=threshold)
                self.assertEqual(F(good,1<<(8*n)),c.exact_pilot(n,threshold))

    def test_delete_largest(self):
        x = [c.UNIT//8,c.UNIT//2,3*c.UNIT//8]
        for n in range(2,7):
            for cut in range(1,2*n):
                exact = sum(prod(x[i] for i in s) for s in product(range(3),repeat=n)
                            if sum(s)-max(s)>=cut)
                self.assertEqual(F(exact,c.UNIT**n),c.low_after_max(x,n,cut))

    def test_delete_before_stop(self):
        a = [(6,3626)]*18+[(4,3626),(0,0)]
        self.assertTrue(c.advance(a))
        self.assertEqual(c.policy(a),0)
        self.assertEqual(c.policy(a[:-1]),4)
        self.assertEqual(c.policy([(8-x,4096-y) for x,y in a[:-1]]),-4)

    @unittest.skipUnless(os.environ.get("TWENTY"),"needs locked records")
    def test_samples(self):
        check = c.run(Path(os.environ["TWENTY"]))
        self.assertEqual(check,json.loads(Path(c.__file__).with_name("twenty_check.json").read_bytes()))
        self.assertEqual(sum(sum(z["stress"].values()) for z in check["audit"]),2520)


if __name__=="__main__":
    unittest.main()

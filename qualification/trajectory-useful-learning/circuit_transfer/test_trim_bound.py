import math
from decimal import Decimal,localcontext
from fractions import Fraction as F
from itertools import combinations,product,combinations_with_replacement
import json
from pathlib import Path
import unittest

import trim_bound as t


class TestTrim(unittest.TestCase):
    def test_capacity(self):
        for m in range(1,8):
            for r in range(1,m+1):
                for L in range(1,8):
                    true = max(sum(v) for v in combinations_with_replacement(range(L+1),m)
                               if sum(v[-r:])<=L)
                    self.assertEqual(true,t.limit(m,r,L))
                    for single in (False,True):
                        bound = min(m,true) if single else true
                        for b in (1,2,5,8):
                            counts = [0]*m
                            windows = list(t.intervals(m,r,b,L,single))
                            self.assertEqual(len(windows),math.ceil(m*b/bound))
                            for start,size in windows:
                                row = [t.load(m,i,start,size) for i in range(m)]
                                self.assertEqual(sum(row),size)
                                self.assertLessEqual(sum(sorted(row)[-r:]),L)
                                if single:
                                    self.assertLessEqual(max(row),1)
                                counts = [a+b for a,b in zip(counts,row)]
                            self.assertEqual(counts,[b]*m)
        with self.assertRaises(ValueError):
            t.limit(11,12)

    def test_order(self):
        for m in range(1,6):
            for v in product(range(5),repeat=m):
                for r in range(1,m+1):
                    top = sum(sorted(v)[-r:])
                    self.assertEqual(top,min(r*j+sum(max(0,x-j) for x in v) for j in range(5)))
                    self.assertEqual(F(top,r),max(F(sum(s),len(s)) for a in range(r,m+1)
                                     for s in combinations(v,a)))

    def test_clipped_moment(self):
        for n,p,z in ((7,F(11,21),F(11,9)),(16,F(9,10),F(2)),(64,F(1,3),F(7,5))):
            for v in range(n+1):
                exact = sum(math.comb(n,j)*p**j*(1-p)**(n-j)*z**max(j-v,0) for j in range(n+1))
                self.assertGreaterEqual(t.binomial_upper(n,p,v,z),exact)

    def test_numerics(self):
        with localcontext() as ctx:
            ctx.prec = 82
            dec = lambda f:Decimal(f.numerator)/Decimal(f.denominator)
            for f in (F(1),F(2),F(7,6),F(21,2)):
                a,b = t.log_bounds(f)
                self.assertLessEqual(dec(a),dec(f).ln())
                self.assertLessEqual(dec(f).ln(),dec(b))
            for x in [F(-1,1000),F(-1,2),F(-7),F(-2048)]:
                self.assertGreaterEqual(Decimal(t.prob(x))/t.SCALE,dec(x).exp())

    def test_history_dependent_sign(self):
        # Shared sign in window one. In window two, agreement changes its dependence.
        p,d,z = F(3,7),F(1,9),F(5,4)
        outcomes = list(product((0,1),repeat=2))
        def law(x,sign):
            a,b = [p+d*s for s in sign]
            return (a if x[0] else 1-a)*(b if x[1] else 1-b)
        moment = F()
        for a,b in product(outcomes,repeat=2):
            for h,j in product((-1,1),repeat=2):
                w = law(a,(h,h))*law(b,(j,j if a[0]==a[1] else -j))/4
                moment += w*z**sum(max(0,x+y-1) for x,y in zip(a,b))
        baseline = (1+(z-1)*p*p)**2
        self.assertGreater(moment,baseline)
        self.assertLess(math.log(moment/baseline),float(4*d*d*(z-1)**2))

    def test_records(self):
        d = t.run()
        self.assertEqual(d,json.loads(Path(t.__file__).with_name("trim_bound.json").read_text()))
        self.assertEqual(d["baseline"]["separate"],[1,224])
        self.assertEqual([min(z["m"] for z in d["results"] if z["fraction"]==str(f)
                                   and z["sufficient"]) for f in t.KNOBS],[64,128,512,16384])
        self.assertEqual(t.schedule(1024,512)["single"],[16,8176])
        self.assertEqual(t.schedule(1024,513)["single"],[32,16352])


if __name__=="__main__":
    unittest.main()

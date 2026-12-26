from fractions import Fraction as F
from itertools import product
from pathlib import Path
from math import comb,prod
import json
import unittest

import reset_bound as r


class Reset(unittest.TestCase):
    def test_indistinguishable(self):
        w = r.D/r.G
        self.assertEqual(w*r.B+(1-w)*r.M,r.P)
        self.assertTrue(r.A<=r.B<=r.M)
        for j in range(1,6):
            open_prob = (1<<j)*r.ALPHA
            self.assertEqual(open_prob/2**j,r.ALPHA)
            self.assertEqual((1-open_prob)*w**j,r.hard(j))

    def test_mixture(self):
        # Randomly assign trials to epochs before observing any outcomes.
        for rates in [(F(1,7),F(2,5)),(F(3,4),F(1,2),F(1,3))]:
            avg = sum(rates)/len(rates)
            n = 4
            total = [F()]*(n+1)
            for schedule in product(rates,repeat=n):
                for bits in product((0,1),repeat=n):
                    total[sum(bits)] += prod(x if d else 1-x for d,x in zip(bits,schedule))/len(rates)**n
            self.assertEqual(total,[comb(n,k)*avg**k*(1-avg)**(n-k) for k in range(n+1)])

    def test_line_to_product(self):
        for ratios in product(map(F,(0,F(1,7),F(1,3),1)),repeat=5):
            hidden = [r.A+2*r.D*x for x in ratios]
            avg = sum(hidden)/5
            self.assertLessEqual(max(0,r.Z-avg),(r.Z-r.A)*prod(1-x for x in ratios))

    def test_cdf_and_derivative(self):
        for x in (F(1,4),F(1,2),r.Q):
            for n in (3,20,99):
                for t in (1,n//2,n):
                    f = lambda k:comb(n,k)*x**k*(1-x)**(n-k)
                    c = sum(f(i) for i in range(t))
                    slope = n*comb(n-1,t-1)*x**(t-1)*(1-x)**(n-t)
                    a,b,d,e = r.envelope(n,t,x)
                    self.assertTrue(a<=c<=b and d<=slope<=e)

    def test_short_tail(self):
        for n in (120,2000,16000):
            for p in (F(1,2),r.Q,r.P):
                i,x = r.mass(n,p)
                j,y = r.mass(n,p,compact=True)
                self.assertTrue(j>=i and j+len(y)<=i+len(x))
                self.assertTrue(all(0<=a<=b for a,b in zip(y,x[j-i:])))
                self.assertLessEqual(sum(y),sum(x))
                self.assertLess(r.UNIT-sum(y),10**6)

    def test_fixed_certificates(self):
        report = json.loads(Path(r.__file__).with_name("reset_bound.json").read_bytes())
        self.assertEqual(report["floors"],[str(r.hard(i)) for i in range(1,6)])
        for row in report["groups"]:
            n,t = row["n"],row["cut"]
            fit = {k:F(v) for k,v in row["line"].items()}
            z = r.Z if row["pooled"] else r.M
            x = fit["anchor"]
            self.assertTrue(r.A<x<=F(t-1,n-1)<z)
            a,b,d,e = r.envelope(n,t,x)
            self.assertEqual(fit["slope"],e)
            self.assertGreaterEqual(fit["intercept"],b-d*(z-x))
            self.assertGreaterEqual(fit["intercept"],r.envelope(n,t,z)[1])
            self.assertEqual(a,fit["anchor_low"])
            self.assertEqual(row["passes"],F(row["false_upper"])<=r.ALPHA and
                             F(row["miss_upper"])<=r.LIMIT)
            self.assertLessEqual(F(row["miss_lower"]),F(row["miss_upper"]))


if __name__=="__main__":
    unittest.main()

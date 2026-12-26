import json
from fractions import Fraction as F
from itertools import product
from math import comb
from pathlib import Path
import unittest

import dense as d
from dense import t
import saturation as s


class Dense(unittest.TestCase):
    def test_actual_counts(self):
        for m in (5,16,23,128,512,1024):
            for r in (1,m//2,m):
                actions = [size for n in (16,8176) for start,size in
                           t.intervals(m,r,n,single=False)]
                g = d.geometry(m,r,8192)
                self.assertEqual(g["windows"],len(actions))
                self.assertEqual(g["area"],sum(x*x for x in actions))
                self.assertEqual(g["largest"],max(t.ceil(x,m) for x in actions))
                self.assertEqual(g["pairs"],sum(actions.count(u)*sum(
                    comb(t.load(m,i,0,u),2) for i in range(m)) for u in set(actions)))

    def test_taylor(self):
        p = F(11,16)
        for z in (F(21,20),F(5,2)):
            for n in range(1,5):
                for v,w in ((0,1),(1,2),(2,6),(3,1)):
                    def envelope(y):
                        return z**min(w,max(y-v,0))
                    def moment(ps):
                        a = [F(1)]
                        for b in ps:
                            a = [u*(1-b)+l*b for u,l in zip(a+[0],[0]+a)]
                        return sum(u*envelope(i) for i,u in enumerate(a))
                    base = moment([p]*n)
                    left = moment([0]+[p]*(n-1))
                    eta = (moment([1]+[p]*(n-1))-left)/base
                    self.assertTrue(0<=eta<=z-1)
                    for sign in product((-1,1),repeat=n):
                        value = moment([p+x*d.D for x in sign])
                        err = value/base-1-sum(sign)*d.D*eta
                        self.assertLessEqual(abs(err),comb(n,2)*d.second(z-1,n))

    def test_modified_reports(self):
        # Arbitrary replacements and withdrawals, independent of any probability assumptions.
        for xs in product(range(5),repeat=4):
            for r in (1,2,3,4):
                for a in range(4):
                    for v,w in ((2,1),(1,3),(0,4)):
                        old = [min(w,max(0,x-v)) for x in xs]
                        # Replacing the smallest by the cap maximizes every upper order sum.
                        new = sorted([w]*a+sorted(old)[a:])
                        self.assertLessEqual(sum(new[-r:]),sum(old)+a*w)

    def test_exact_clipped_moments(self):
        for n,p,z in ((9,F(2,5),F(5,4)),(24,F(1,7),F(41,40))):
            for v in range(n):
                for w in (1,n-v):
                    actual = sum(comb(n,j)*p**j*(1-p)**(n-j)*z**min(w,max(0,j-v))
                                 for j in range(n+1))
                    self.assertGreaterEqual(s.top(n,p,v,w,z),actual)

    def test_single(self):
        for f in t.KNOBS:
            x = t.evaluate(16384,f)
            y = d.certify(16384,f)
            self.assertEqual(y["full"]["largest"],1)
            self.assertEqual(y["full"]["pairs"],0)
            for key in ("false","miss","advance"):
                self.assertLessEqual(y["base"][key],x[key])

    def test_receipts(self):
        a,b = d.run(),s.run()
        for raw,name in ((a,"dense"),(b,"saturation")):
            self.assertEqual(raw,json.loads(Path(d.__file__).with_name(name+".json").read_text()))
            for row in raw["rows"]:
                self.assertFalse(row["first_unproven"]["sufficient"])
                if row["accepted"]:
                    self.assertTrue(row["accepted"]["sufficient"])
                    self.assertEqual(row["accepted"]["replaced"]+1,row["first_unproven"]["replaced"])
        for x,y in zip(a["rows"],b["rows"]):
            self.assertLessEqual(x["first_unproven"]["replaced"],y["first_unproven"]["replaced"])
            if x["m"]==512 and x["r"]==256:
                self.assertIsNone(x["accepted"])
                self.assertEqual(y["accepted"]["replaced"],3)


if __name__=="__main__":
    unittest.main()

from fractions import Fraction as F
from itertools import product
from pathlib import Path
from random import Random
import json
import os
import unittest

import participation as p


class Participation(unittest.TestCase):
    def test_threshold(self):
        for n in (2,3,4):
            for incomes in product((-2,1),repeat=n):
                for reward in (0,1,5,7):
                    earned = list(map(F,incomes))
                    proof = p.bounds(earned,F(reward),[F(reward)]*n)
                    deficit = sum(max(0,-i) for i in incomes)
                    single = max(max(0,-i) for i in incomes)
                    self.assertEqual(F(proof["exclusive"]),max(F(deficit-reward),single,F(reward,n-1)))

    def test_lp(self):
        from scipy.optimize import linprog
        rng = Random(72)
        for n in (2,5,15):
            for _ in range(8):
                a = [F(rng.randint(-10,10),3) for i in range(n)]
                h = [F(rng.randint(0,20),3) for i in range(n)]
                r = F(rng.randint(0,10),3)
                # Variables are each net return followed by additional full-only credit.
                solved = linprog([0]*n+[1],
                    A_ub=[[int(i==j)-1 for j in range(n)]+[0] for i in range(n)],
                    b_ub=[-float(sum(a)-a[i]+h[i]) for i in range(n)],
                    A_eq=[[1]*n+[-1]],b_eq=[float(sum(a)+r)],
                    bounds=[(max(0,float(s)),None) for s in a]+[(0,None)])
                self.assertTrue(solved.success)
                self.assertAlmostEqual(solved.fun,float(F(p.bounds(a,r,h)["exclusive"])),places=9)

    def test_case(self):
        record = json.loads(Path(__file__).with_name("participation.json").read_bytes())
        self.assertFalse(record["payment"])
        c = record["cases"]
        self.assertEqual(c["normal"]["losses"],3)
        self.assertEqual(list(map(bool,c["uninformative"]["ticks"])).count(True),5)
        for row in c.values():
            v = list(map(F,row["zero_values"]))
            for desc in row["audit"].values():
                z = desc["outside"]
                subsidy = F(z["exclusive"])
                topups = list(map(F,z["support"]))
                net = [x+y for x,y in zip(v,topups)]
                self.assertEqual(sum(net),F(desc["excess"])+subsidy)
                self.assertEqual(len(net),p.N)
                self.assertTrue(all(t>=max(0,a) for t,a in zip(net,v)))
                self.assertLessEqual(max(topups),subsidy)
                self.assertFalse(z["possible"])

    @unittest.skipUnless(os.environ.get("COLLECT"),"requires public receipts")
    def test_upstream(self):
        self.assertEqual(p.audit(Path(os.environ["COLLECT"])),
                         json.loads(Path(__file__).with_name("participation.json").read_bytes()))

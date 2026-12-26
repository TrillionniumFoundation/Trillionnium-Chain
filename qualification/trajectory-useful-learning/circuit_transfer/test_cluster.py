import json
from itertools import product
from math import comb
import os
from pathlib import Path
import unittest

import cluster as c
from cluster import F


class Rates(unittest.TestCase):
    def test_vector(self):
        for n in (0,1,2,8,20,74):
            for q in (F(1,5),F(1,2),F(9,10),F(1,100)):
                start,vec = c.mass(n,q)
                self.assertLessEqual(sum(vec),c.UNIT)
                for i,v in enumerate(vec,start):
                    actual = comb(n,i)*q**i*(1-q)**(n-i)
                    self.assertLessEqual(F(v,c.UNIT),actual)

    def test_mixture(self):
        for n,b in ((2,3),(3,4),(4,1)):
            for p,d in ((F(1,2),F(0)),(F(4,7),F(2,7))):
                truth = [F(0)]*(n*b+1)
                for signs in product((-1,1),repeat=n):
                    for xs in product(range(b+1),repeat=n):
                        weight = F(1,1<<n)
                        for x,s in zip(xs,signs):
                            q = p+s*d
                            weight *= comb(b,x)*q**x*(1-q)**(b-x)
                        truth[sum(xs)] += weight
                self.assertEqual(sum(truth),1)
                for k in range(len(truth)+1):
                    a,z = c.tail(n,b,p,d,k)
                    self.assertLessEqual(a,sum(truth[k:]))
                    self.assertGreaterEqual(z,sum(truth[k:]))

    def test_infeasible(self):
        x = json.loads(Path(__file__).with_name("cluster.json").read_bytes())
        for row in x["rows"]+[x["alternate"]]:
            a,b = map(F,row["raw_null"])
            lo,hi = map(F,row["raw_power"])
            self.assertTrue(0<=b-a<F(1,10**26))
            self.assertTrue(0<=hi-lo<F(1,10**26))
            self.assertEqual(max(F(0),a-F(row["pilot_upper"])),F(row["false_lower"]))
            self.assertEqual(1-hi,F(row["miss_lower"]))
            self.assertEqual(row["excludes_all"],F(row["delta"])>=F(4,1000))

    @unittest.skipUnless(os.environ.get("COLLECT"),"upstream snapshot required")
    def test_reproduce(self):
        self.assertEqual(c.result(Path(os.environ["COLLECT"])),
                         json.loads(Path(__file__).with_name("cluster.json").read_bytes()))

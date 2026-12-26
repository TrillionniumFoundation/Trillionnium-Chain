from fractions import Fraction as F
from itertools import permutations,product
from pathlib import Path
import json
import os
from random import Random
import unittest
import quota_batch as b
import quota_extremes as e


def alternatives(q,rows):
    for seq in set(permutations([i for i,n in enumerate(q) for _ in range(n)])):
        yield [row[s] for row,s in zip(rows,seq)]


def direct(z):
    # Count all selected positions in twentieths, no cutoff or DP.
    n = len(z)
    worst = sum(sorted(z)[j//20] for j in range(n))
    return F(worst,200*n),F(4*sum(z)+worst,800*n)-F(1,100)


class QuotaBatch(unittest.TestCase):
    def test_exhaustion(self):
        rng = Random(38191)
        for n in (0,1,5,11,12,13,31,32,33,75,125):
            for _ in range(3):
                fixed = sorted(rng.randrange(-250,200) for _ in range(n))
                split = [(q,[tuple(rng.randrange(-250,200) for j in q) for i in range(sum(q))])
                         for q in ((1,1,2),(1,3))]
                all_values = [direct(fixed+x+y) for x,y in product(*(alternatives(*g) for g in split))]
                tail,marginal,changed,den = b.tails(fixed,split)
                self.assertEqual(den,len(all_values))
                self.assertEqual(tail,sum(w for w,z in all_values)/den)
                self.assertGreaterEqual(tail,marginal)
                bounds = e.extremes(fixed,split,0)
                self.assertEqual(bounds["low"]["J"],min(z for w,z in all_values))
                self.assertEqual(bounds["high"]["J"],max(z for w,z in all_values))

    def test_fixed(self):
        r = [-250,-120,0,10,50,199]*20
        t,j = direct(r)
        self.assertEqual(b.tails(sorted(r),[]),(t,t,0,1))
        v = e.extremes(sorted(r),[],0)
        self.assertEqual(v["low"]["J"],v["high"]["J"])
        self.assertEqual(v["low"]["J"],j)

    def test_fraction(self):
        self.assertEqual(direct([0]*20+[-200])[0],F(-20,21))
        self.assertRaises(ValueError,b.distribution,(2,1),(0,1,1,0))
        self.assertRaises(ValueError,e.decode,0,(1,1))

    def test_report(self):
        read = lambda name:json.loads(Path(__file__).with_name(name+".json").read_bytes())
        rep = read("quota_batch")
        for k,arms in read("quota_extremes").items():
            for arm,t in arms.items():
                item = rep[k]["arms"][arm]
                self.assertEqual(sum(w for _,w in item["rescue_pmf"]),item["tables"])
                self.assertEqual([item["rescue_pmf"][p][0] for p in (0,-1)],item["rescue_range"])
                self.assertLessEqual(F(t["low"]["J"]),F(item["expected_J"]))
                self.assertLessEqual(F(item["expected_J"]),F(t["high"]["J"]))

    @unittest.skipUnless(os.getenv("QPACK"),"public input panel")
    def test_exact(self):
        args = [os.environ[k] for k in ("DMETA","MATRIX","QPACK")]
        for module in (b,e):
            actual = json.loads(json.dumps(module.run(*args),default=str))
            self.assertEqual(actual,json.loads(Path(module.__file__).with_suffix(".json").read_bytes()))

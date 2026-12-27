from collections import Counter
from fractions import Fraction as F
from itertools import product,combinations
import json
from math import comb
from pathlib import Path
import os
import unittest
import order_sample as a

RESULT = json.loads(Path(__file__).with_name("order_sample.json").read_bytes())


def naive(entries,d):
    # Enumerate physical subsets, not counts of positives or the polynomial over lengths.
    n = len(entries)
    lengths = [z for z,h in entries]
    totals = [F(0)]*6
    for flags in product((0,1),repeat=n):
        k = sum(flags)
        h = sum(x*y for x,(l,y) in zip(flags,entries,strict=True))
        net = sum((l if hit else -2) for seen,(l,hit) in zip(flags,entries,strict=True) if not seen)
        limit = a.bound(lengths,k,h)
        chance = F((d-1)**(n-k),d**n)
        for j,value in enumerate([limit>0,net>0,limit>0 and net<=0,net<limit,net,net if limit>0 else 0]):
            totals[j] += chance*value
    return list(map(str,totals))


class UtilityAudit(unittest.TestCase):
    def test_full_small_populations(self):
        for n in range(10):
            for k in range(n+1):
                count = comb(n,k)
                tails = []
                for wins in range(n+1):
                    hits = [sum(i<wins for i in subset) for subset in combinations(range(n),k)]
                    tails.append([sum(x>=j for x in hits) for j in range(k+1)])
                    self.assertLessEqual(20*sum(a.lower(n,k,x)>wins for x in hits),count)
                for h in range(k+1):
                    self.assertEqual(a.lower(n,k,h),next(i for i,v in enumerate(tails) if 20*v[h]>count))

    def test_boundary(self):
        self.assertEqual(a.lower(20,1,1),2)
        self.assertEqual(a.bound([],0,0),0)
        self.assertEqual(a.bound([7,4,3],0,0),-6)
        self.assertEqual(a.bound([7,4,3],3,2),0)
        for x in [(-1,0,0),(3,4,2),(2,1,2),(2,1,-1),(2,1,True)]:
            with self.assertRaises(ValueError):
                a.lower(*x)
        for x in ([[1,0,1],[1,0,1]],[[1,0,0]],[[2,0,-2]],[[2,0,True]]):
            with self.assertRaises(ValueError):
                a.evaluate(x)

    def test_power(self):
        for n in range(8):
            lengths = [1+i%3 for i in range(n)]
            for bits in product((0,1),repeat=n):
                rows = list(zip(lengths,bits,strict=True))
                pop = Counter(rows)
                table = [[w,pop[w,0],pop[w,1]] for w in sorted(set(lengths))]
                metrics = a.evaluate(table)
                for d in a.DENOMS:
                    self.assertEqual(metrics["rates"][str(d)],naive(rows,d))

    def test_summary(self):
        self.assertEqual(RESULT["primary"]["counts"],[55,27,28,97,41])
        self.assertFalse(RESULT["settlement"])
        self.assertTrue(all(s["eligible"]==0 for s in RESULT["summary"].values()))
        power,positive,false,miss,value,filtered = map(F,RESULT["primary"]["rates"]["4"])
        self.assertEqual(value,F(123,4))
        self.assertTrue(0<false<miss<power<F(1,20)<filtered<positive)
        self.assertTrue(F(RESULT["primary"]["rates"]["2"][5])<0)

    @unittest.skipUnless(os.getenv("HANDOFF_DIR"),"pinned score histograms")
    def test_sources(self):
        self.assertEqual(a.report(os.environ["HANDOFF_DIR"]),RESULT)


if __name__=="__main__":
    unittest.main()

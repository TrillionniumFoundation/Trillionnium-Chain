"""Finite interval checks, workload identities and replay integrity."""
from collections import Counter
from copy import deepcopy
from itertools import product
import unittest

import account as a
import verify_pairs as v


class Accounting(unittest.TestCase):
    def test_interval_sum(self):
        for start_a,end_a,start_b,end_b in product(range(7),repeat=4):
            if start_a>=end_a or start_b>=end_b:
                continue
            left=set(range(start_a,end_a))
            right=set(range(start_b,end_b))
            expected=len(left),len(right),len(left&right),7-len(left|right),7
            self.assertEqual(v.occupancy([0,1,6,start_a,end_a,start_b,end_b,7]),expected)

    def test_reopen_aggregate_bounds(self):
        # With no per-call breakdown, the same two totals can describe disjoint
        # work or perfectly matched work. Times are nonnegative integers.
        for x,y in product(range(6),repeat=2):
            savings=[sum(min(i,j) for i,j in zip(a,b,strict=True))
                     for a in product(range(x+1),repeat=3) if sum(a)==x
                     for b in product(range(y+1),repeat=3) if sum(b)==y]
            self.assertEqual((min(savings),max(savings)),(0,min(x,y)))

    def test_budget(self):
        for old in a.historical():
            n=160
            best=old["max_uniform_online_overhead_ns"]
            self.assertLess(n*best,old["online_overlap_limit_ns"])
            self.assertGreaterEqual(n*(best+1),old["online_overlap_limit_ns"])

    def test_orders(self):
        arms=list(v.c.plans(False))
        self.assertEqual(len(arms),18)
        for batch in (64,256):
            for slot in range(3):
                ids=[m for b,h,r,i,m in arms if b==batch and i==slot]
                self.assertEqual(Counter(ids),Counter(v.c.MODES))
        self.assertEqual(v.digest(v.c.generate()),v.c.PIN)

    def test_work_preservation(self):
        for b in (64,256):
            hist=v.prior.history(128,b)
            events=[(0,q[0],row[0]) for row in hist["blocks"] for q in row[-1]]
            events.extend((1,q[0],128) for q in hist["final"])
            self.assertEqual(events,list(v.intervals(128)))
            final={r[0] for r in hist["final"] if r[4]}
            admitted={r[0] for block in hist["blocks"] for r in block[-1] if r[4]}
            self.assertEqual(final,admitted)
            self.assertEqual(len(final),80)
            self.assertEqual(hist["final"][-1],hist["blocks"][-1][-1][-1])


class Native(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.archive=v.HERE/"observations"
        cls.data=v.read(cls.archive)

    def test_observations(self):
        self.assertEqual(len(self.data),21)
        self.assertEqual(sum(len(row[2]) for row in self.data.values()),4410)
        self.assertEqual(a.report(self.archive),(v.HERE/"summary.json").read_bytes())

    def test_timer_reconciliation(self):
        sample,intervals=self.data[(64,16,0,0,"direct")][1:]
        v.verify_sample(sample,intervals,"direct",64,16)
        for field in (0,1,2,3,5,7):
            modified=deepcopy(intervals)
            modified[0][field]+=max(intervals[0])+100
            with self.subTest(field=field),self.assertRaises(ValueError):
                v.verify_sample(sample,modified,"direct",64,16)
        modified=deepcopy(sample)
        modified["requery"][0]+=1
        with self.assertRaises(ValueError):
            v.verify_sample(modified,intervals,"direct",64,16)

    def test_full_cost_identity(self):
        for point,data in self.data.items():
            if point[1]!=128:
                continue
            case=a.metrics(data)
            for key in ("left","right","overlap","outside","span","n","overlapping"):
                self.assertEqual(case["total"][key],case["online"][key]+case["reopen"][key])
            if point[-1]!="paired":
                self.assertEqual(case["total"]["overlap"],0)


if __name__=="__main__":
    unittest.main()

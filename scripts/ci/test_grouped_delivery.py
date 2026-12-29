"""Offline equality checks for the exact deadline and lane-count planners."""
from itertools import combinations, product
from pathlib import Path
import runpy
import unittest

ROOT=Path(__file__).resolve().parent
e=runpy.run_path(str(ROOT/"minimize_roles.py"))
solve=e["minimize_roles"]
brief=e["summarize"]
one=10**9


class GroupedDelivery(unittest.TestCase):
    def test_two_charged_lanes(self):
        base=((one,0),)*3
        args=(2,8,base,[(7,2),(6,2)])
        result,report=solve(*args)
        self.assertEqual((12,[6,6]),result)
        self.assertTrue(report['certified'])
        self.assertEqual(brief(result,8)['control_bytes'],16)
        self.assertEqual(report['baseline']['control_bytes'],24)
        limited,status=solve(*args,budget=0)
        self.assertFalse(status['certified'])
        self.assertEqual(limited[0],12)
        self.assertEqual(brief(limited,8),report['baseline'])

    def test_large_equal_class(self):
        n,m=8,1024
        result,details=solve(1,78,[(one,0)]*n,[(255,2)]*m)
        t,masks=result
        self.assertEqual(334,t)
        self.assertTrue(details['certified'])
        self.assertEqual(len(masks),m)
        self.assertTrue(all(x.bit_count()==2 for x in masks))
        self.assertEqual([sum((x>>i)&1 for x in masks) for i in range(n)],[256]*n)

    def test_cache_and_availability(self):
        a=((one,0),)*3
        self.assertEqual(solve(10,1,a,[(0,0),(2,0)])[0],(0,[0,0]))
        self.assertIsNone(solve(10,1,a,[(2,2)])[0])
        self.assertEqual(solve(10,1,a,[(0,0),(6,2)])[0],(11,[0,6]))

    def test_small_exhaustive(self):
        lanes=[(one,1),(700000003,4),(1250000007,3)]
        singles=[(a,r)for a in range(8)for r in range(a.bit_count()+1)]
        for rows in product(singles,repeat=2):
            choices=[list(combinations([i for i in range(3)if a>>i&1],r)) for a,r in rows]
            candidates={}
            for pick in product(*choices):
                counts=[sum(i in x for x in pick) for i in range(3)]
                times=[((17*c+7)*one+rate-1)//rate+delay if c else 0
                       for c,(rate,delay) in zip(counts,lanes)]
                candidates[tuple(sum(1<<i for i in stripe) for stripe in pick)]=(
                    max(times),sum(x>0 for x in counts))
            (t,masks),info=solve(17,7,lanes,rows)
            self.assertTrue(info['certified'])
            self.assertEqual(candidates[tuple(masks)],min(candidates.values()))
            self.assertEqual(t,min(candidates.values())[0])


if __name__=='__main__':
    unittest.main()

from fractions import Fraction as Q
from itertools import product
import unittest

from retention import SCHEDULE, recompute, region


class Retention(unittest.TestCase):
    def test_replay(self):
        old = [1,1,0,1,0,1]
        new = [0,Q(1,3),Q(1,2),Q(1,2),1,Q(3,4)]
        records = list(zip(SCHEDULE,new,old))
        self.assertEqual(recompute(records,"rollback"),dict(observed=32,retain=8,scans=3))
        self.assertEqual(recompute(records,"long_rollback"),recompute(records,"rollback"))
        self.assertEqual(recompute(records,"filter")["retain"],128)
        self.assertEqual(recompute(records,"new_only")["retain"],32)
        self.assertEqual(recompute(records,"long_filter")["retain"],"all")
        with self.assertRaises(ValueError):
            recompute(records[:-1],"filter")

    def test_boundaries(self):
        for a,f,w,v in product([Q(i,4) for i in range(5)],repeat=4):
            for c in (f,(1+f)/2):
                bounds = region((a,w),(f,v),c)
                for p in (Q(), Q(1,10), Q(1), bounds["new_upper_exclusive"]):
                    target = (1-p)*a+p*f>c
                    self.assertEqual(target,p<bounds["new_upper_exclusive"])
                    self.assertEqual((1-p)*v+p*w>=v, p==0 or not bounds["old_requires_zero"])

    def test_sharp_pairing_bounds(self):
        # Exhaust all correct/incorrect joint tables from four equally weighted positions.
        buckets = {}
        for pairs in product(((0,0),(0,1),(1,0),(1,1)),repeat=4):
            f,g = [Q(sum(x),4) for x in zip(*pairs)]
            buckets.setdefault((f,g),set()).add(Q(pairs.count((1,0)),4))
        for (f,g),losses in buckets.items():
            bounds = region((Q(1),g),(Q(),f),Q())
            self.assertEqual(min(losses),bounds["guaranteed_old_loss_mass"])
            self.assertEqual(max(losses),bounds["worst_old_loss_mass"])

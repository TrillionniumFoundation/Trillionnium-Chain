import json
import os
from pathlib import Path
import unittest
from itertools import permutations,product
from collections import Counter
from fractions import Fraction as F
import check_handoff as h


class Handoff(unittest.TestCase):
    def test_simple(self):
        for x in ((1,0),(2,2,1),(0,1,2,3),(3,3,0,0),(1,1,2,3,5,3)):
            ref = {v for v in permutations(x) if all(i!=j for i,j in enumerate(v))}
            self.assertCountEqual(list(h.graphs(Counter(x))),ref)

    def test_linear_price(self):
        self.assertIsNone(h.interval((7,3),[(8,2)]))
        self.assertIsNone(h.interval((7,3),[(8,3)]))
        self.assertEqual(h.interval((7,3),[(8,6),(6,2)]),[F(1,3),F(1)])
        self.assertEqual(h.interval((8,1),[(8,2)]),[0,None])

    def test_sorting(self):
        for base in range(-2,3):
            for xs in product((-1,0,1),repeat=4):
                vals = [base+sum(x*t for x,t in zip(xs,w)) for w in product((0,1),repeat=4) if sum(w)==2]
                self.assertEqual((min(vals),max(vals)),(base+sum(sorted(xs)[:2]),base+sum(sorted(xs)[2:])))

    def test_known(self):
        d = json.loads(Path(__file__).with_name("handoff.json").read_bytes())
        for m in d["verified"].values():
            a = m["observed"][0]
            self.assertTrue(m["strict_both"]>0 and m["optimal_price_interval"] is None)
            self.assertLessEqual(a,m["best_same"][0])
            self.assertLessEqual(m["best_same"][0],m["per_source_best"])
            self.assertLessEqual(m["per_source_best"],m["per_task_best"])
        self.assertEqual(d["sensitivity_only"]["attainable"],[-25,32])

    @unittest.skipUnless(os.getenv("DMETA") and os.getenv("MATRIX"),"fixed inputs required")
    def test_rebuild(self):
        d = h.main(os.environ["DMETA"],os.environ["MATRIX"])
        self.assertEqual(json.loads(json.dumps(d,default=str)),
                         json.loads(Path(__file__).with_name("handoff.json").read_bytes()))

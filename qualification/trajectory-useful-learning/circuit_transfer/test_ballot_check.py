from fractions import Fraction as Q
from itertools import product
import json
import os
from pathlib import Path
import unittest

import ballot_check as b


class Recheck(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(Path(__file__).with_name("ballot_check.json").read_bytes())

    def test_coverage(self):
        self.assertEqual((self.data["probabilities"],self.data["expectations"]),(624,672))
        self.assertEqual(sum(r["checks"] for row in self.data["comparisons"].values()
                             for r in row["extremes"].values()),1109)
        self.assertFalse(self.data["accept"])

    def test_envelope(self):
        for r in b.LEVELS:
            p = b.bound(84,r)
            self.assertEqual(p,tuple(1-x for x in reversed(p)))
            self.assertEqual(p[84],Q(1,2))
            self.assertEqual(p[85],r/(1+r))
            for i in range(86,169):
                self.assertEqual(1-p[i-2],r*(1-p[i]))

    def test_replacement_bounds(self):
        for w in product(range(4),repeat=3):
            if sum(w)==0:
                continue
            for method in ("central","local"):
                clear = list(b.variants(w,method,"withdraw"))
                broad = list(b.variants(w,method,"substitute"))
                self.assertLessEqual(min(broad),min(clear))
                self.assertGreaterEqual(max(broad),max(clear))
                self.assertEqual(1-max(broad),min(b.variants(w[::-1],method,"substitute")))

    def test_known_edge(self):
        self.assertEqual(b.local((0,0,0),Q(3),0),0)
        self.assertEqual(b.local((0,0,0),Q(3),1),1)
        self.assertEqual(b.local((0,2,0),Q(3),1),Q(3,4))
        self.assertEqual(b.trusted((3,0,3),Q(3)),Q(1,2))

    def test_ranking(self):
        def row(key,method):
            data = self.data["comparisons"][key]
            return [Q(data["reference"]),Q(data[method]),
                    Q(data["extremes"][method+"/withdraw"]["lower"]),
                    Q(data["extremes"][method+"/substitute"]["lower"])]
        x,t,w,bad = row("own-all/component","central")
        self.assertTrue(t>x>w>bad)
        for method in ("central","local"):
            for unit in ("component","episode"):
                x,t,w,bad = row("three-roles/"+unit,method)
                self.assertTrue(t>=w>=bad>x)

    @unittest.skipUnless(os.getenv("BALLOT69"),"requires the public eight-fold record")
    def test_pinned(self):
        self.assertEqual(self.data,b.run(Path(os.environ["BALLOT69"])))


if __name__=="__main__":
    unittest.main()

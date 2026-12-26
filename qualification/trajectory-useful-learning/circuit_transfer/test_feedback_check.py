import json
import os
from pathlib import Path
import random
import unittest

import feedback_check as c


class Boundary(unittest.TestCase):
    def test_intervals(self):
        rng = random.Random(472)
        for _ in range(300):
            x = rng.randrange(1,500000)
            n = rng.randrange(400)
            a,b,e = c.power(x,n)
            self.assertLessEqual(a<<e,pow(x,n))
            self.assertGreaterEqual(b<<e,pow(x,n))
            self.assertGreater(a,0)
        for x in (-1,0,1.5,True):
            with self.assertRaises(ValueError):
                c.power(x,1)

    def test_power(self):
        rng = random.Random(473)
        for _ in range(300):
            n = rng.randrange(1,400)
            k = rng.randrange(n+1)
            b = rng.randrange(1,4096)
            q = rng.randrange(85,91)
            expected = (b*n<=k*4096 and b*100<4096*q and
                        (4096*q)**k*(4096*(100-q))**(n-k) >= 1440*(100*b)**k*(100*(4096-b))**(n-k))
            self.assertEqual(c.evidence(k,n,b,q),expected)
        c.boundary(1,1,2)
        self.assertRaises(ValueError,c.boundary,1,1,1)
        self.assertRaises(ValueError,c.boundary,1,1,3)

    @unittest.skipUnless(os.environ.get("CPACK"),"upstream blocks not set")
    def test_public(self):
        root = Path(os.environ["CPACK"])
        result = c.verify(root)
        self.assertEqual(result,json.loads(Path(__file__).with_name("feedback_check.json").read_bytes()))
        self.assertFalse(result["eligible_for_payment"])
        a = c.reader(root,"calibrate_blocks.json",c.BLOCKS)
        b = c.reader(root,"calibrate_result.json",c.FIT)
        b["cohorts"]["1"]["sequence"][1][2] += 1
        self.assertRaises(ValueError,c.audit,a,b)

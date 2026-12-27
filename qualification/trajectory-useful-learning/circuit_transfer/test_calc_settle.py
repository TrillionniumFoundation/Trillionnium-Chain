from fractions import Fraction as F
from itertools import product
from pathlib import Path
import json
import os
import unittest
import calc_settle as c


class Protection(unittest.TestCase):
    def test_two_states(self):
        # In each state total benefit is two. The same transfer cannot protect both owners.
        cases = [[(a,0),(2-a,0),(0,0),(0,0)] for a in (3,-1)]
        r = c.certificate(cases)
        self.assertEqual(r["limit"],["inf",None,None])
        self.assertEqual(r["units200"]["1"],[400,[-200,-200,0,0],-400,None])
        self.assertEqual(c.transfers([1,-2,3,0]),[-1,2,-1,0])

    def test_exact(self):
        self.assertEqual(c.threshold([(1,7),(5,28),(0,0)]),"1/7")
        self.assertEqual(c.threshold([(0,7)]),"0")
        self.assertEqual(c.threshold([(1,0)]),"inf")
        self.assertIsNone(c.threshold([(-1,0)]))
        self.assertEqual(c.payoff({"Body":"5,000 and 2","Answer":"2500"}),[0,0,0,1])

    def test_uncompressed(self):
        z = json.loads(Path(__file__).with_name("calc_settle.json").read_bytes())
        for k in ("joint","body"):
            table = z[k]["raw"]
            for name,drop in (("withdraw",True),("fixed",False)):
                for mask in range(16):
                    cases = c.exposure(table,mask,drop)
                    actual = z[k]["certificates"][name][str(mask)]
                    self.assertEqual(c.certificate(cases),actual)
                    for limit in (F(0),F(1,200)):
                        scaled = [min(200*a-200*limit*b for a,b in v) for v in zip(*cases)]
                        self.assertEqual(scaled,actual["units200"][str(int(limit*200))][1])
                    if mask==15:
                        rows = [c.add(v) for v in product(*zip(*cases))]
                        self.assertEqual(c.threshold(rows),actual["limit"][2])
        t = z["joint"]["certificates"]["withdraw"]
        self.assertEqual([i for i in range(1,16) if t[str(i)]["units200"]["1"][3] is not None],[11])
        self.assertEqual(t["11"]["limit"][2],"7/1326")
        self.assertEqual(t["15"]["limit"][2],"2/1983")
        self.assertEqual(t["15"]["units200"]["1"][0:3],[2614,[-1666,-57,1800,-1660],-1583])
        self.assertFalse(z["settlement"] or z["real_transfer"])

    @unittest.skipUnless(os.getenv("TRANSFER_INPUT") and os.getenv("CALC_BASE"),"public source")
    def test_full(self):
        result = c.report(Path(os.environ["TRANSFER_INPUT"]),Path(os.environ["CALC_BASE"]))
        self.assertEqual(c.encode(result)+b"\n",Path(__file__).with_name("calc_settle.json").read_bytes())

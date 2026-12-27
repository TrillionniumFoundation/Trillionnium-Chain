from fractions import Fraction as F
from pathlib import Path
import json
import os
import unittest

import calc_pool as c


def result():
    return json.loads(Path(__file__).with_name("calc_pool.json").read_bytes())


class Balance(unittest.TestCase):
    def test_cross(self):
        r = result()
        self.assertEqual([F(z["sum"]) for z in r["prior"]],[F(-2000,1491),F(-1188533,149100)])
        for z in r["prior"]:
            self.assertEqual(sum(map(F,z["floor"])),F(z["sum"]))
        self.assertEqual(r["choices"],[12000,35784,4473])
        self.assertFalse(r["settlement"] or r["production"])

    def test_counterfactual_call(self):
        x = c.np.zeros((8,2))
        x[:,0] = 1
        y = c.np.zeros((8,4),dtype=int)
        y[:,1] = 1
        ledger = c.episodes(list(range(8)),x,y,[1])[1]
        self.assertEqual(ledger[0][0],[0,0,3,0])
        self.assertEqual(ledger[1][1],[1,0,0,1])
        self.assertEqual(ledger[4][0],[1,0,3,0])
        self.assertEqual(ledger[7][3],[1,0,0,1])

    def test_tight(self):
        z = result()
        rows = [v for p in z["paths"].values() for v in p.values()]
        self.assertEqual(len(rows),24)
        self.assertEqual(sum(row["audits"] for row in rows),7537)
        self.assertEqual(sum(v<0 for row in rows for v in row["steps"]),55)
        self.assertEqual(z["capital"],2226)
        self.assertEqual(z["worst"],2317)
        alpha = F(z["keep"])
        self.assertEqual(alpha,F(1925,3667))
        def floor(t):
            return min(t*v+(1-t)*F(row["net"],4) for row in rows for v in row["owners"])
        self.assertEqual(floor(alpha),0)
        self.assertLess(floor(alpha+F(1,10**9)),0)
        smallest = 0
        for row in rows:
            self.assertEqual(sum(row["owners"]),sum(row["steps"]))
            self.assertEqual(row["net"],sum(row["steps"]))
            for k in range(9):
                smallest = min(smallest,sum(row["steps"][:k]))
        self.assertEqual(-smallest,z["capital"])

    @unittest.skipUnless(os.getenv("COSEAL175"),"public raw source records")
    def test_public(self):
        v = c.report(*(Path(os.environ[k]) for k in
            ("ARITHMETIC_ROOT","TRANSFER_INPUT","COG175","CALC_BASE","COSEAL175")))
        self.assertEqual(c.encode(v)+b"\n",Path(__file__).with_name("calc_pool.json").read_bytes())

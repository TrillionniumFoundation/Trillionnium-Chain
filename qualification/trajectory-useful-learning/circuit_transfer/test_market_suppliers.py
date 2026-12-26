from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import unittest

from market_suppliers import CHECK,HERE,PLAN,analysis,units


class Supply(unittest.TestCase):
    def test_linear(self):
        table=[[[1200+(i+1)*int(bool(mask&(1<<i))),2000,0] for i in range(4)]
               for mask in range(16)]
        d=analysis(table)
        self.assertEqual(d["orders"]["0"],24)
        self.assertEqual(d["bad"],0)
        self.assertEqual(d["best"],[15])
        for i,r in enumerate(d["rows"]):
            self.assertEqual(r["mean"],i+1)
            self.assertEqual(r["last"],i+1)
            self.assertEqual(r["others_last"],0)
            self.assertEqual(sum(r["by_receiver"]),r["mean"])

    def test_reversal(self):
        table=[[[1100+3*mask.bit_count()-4*int(mask==15),2000,0] for i in range(4)]
               for mask in range(16)]
        d=analysis(table)
        self.assertEqual(d["bad"],4)
        self.assertTrue(all(r["reversal"] for r in d["rows"]))
        self.assertEqual(d["all"],32)
        self.assertEqual(d["best"],[7,11,13,14])
        self.assertEqual(d["opportunity"],4)

    def test_units(self):
        self.assertEqual(units((1200,2200,0))-units((1200,2200,96)),195)
        for item in [(0,1500,0),(True,2000,32),(1000,2000,64.0),(1000,2000,33)]:
            with self.assertRaises(ValueError):
                units(item)

    def test_against_raw(self):
        r=json.loads((HERE/"market_suppliers.json").read_bytes())
        self.assertEqual(sha256((HERE/"MARKET_PLAN.md").read_bytes()).hexdigest(),PLAN)
        self.assertEqual(sha256((HERE/"market_check.json").read_bytes()).hexdigest(),CHECK)
        self.assertFalse(r["passed"])
        records=[v for a in r["results"].values() for v in a.values()]
        self.assertEqual(len(records),16)
        for record in records:
            rebuilt=json.loads(json.dumps(analysis(record["table"]),default=str))
            self.assertEqual(record["summary"],rebuilt)
            self.assertGreater(Q(rebuilt["all"]),0)
        self.assertEqual(sum(v["summary"]["bad"] for v in records),182)
        self.assertEqual(sum(v["summary"]["orders"]["0"] for v in records),29)
        key=r["results"]["forward_0"]["choose"]["summary"]
        self.assertEqual(key["best"],[14])
        self.assertTrue(all(v["reversal"] for v in key["rows"]))

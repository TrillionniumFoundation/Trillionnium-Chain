from copy import deepcopy
from fractions import Fraction as F
import json
import os
from pathlib import Path
import unittest

from robust_edge import BASE,PINS,confirm,decode,encode,fraction,load,lottery,main


class Edge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.proof = json.loads((BASE/"edge_proofs.json").read_bytes())
        cls.root = Path(os.environ["EDGE_DATA"])
        cls.table = {d:load(cls.root,d)[0] for d in PINS}

    def test_rebuild(self):
        result = main(self.root)
        self.assertEqual(encode(result)+b"\n",(BASE/"robust_edge.json").read_bytes())
        a,r = result["results"]
        self.assertEqual([a["filters"][-1]["no_loss"],r["filters"][-1]["no_loss"]],[6,4])
        self.assertEqual(a["filters"][2]["fixed"]["edges"],[6,7])
        self.assertEqual(r["filters"][-1]["price"],1355)
        self.assertLess(r["best_case"],r["required"])

    def test_mixed(self):
        for d,rows in self.table.items():
            for b,proof in enumerate(self.proof[d]):
                v = confirm(rows,b,proof)
                parts = lottery(list(map(F,proof["x"])),b)
                self.assertLessEqual(len(parts),13)
                self.assertEqual(sum(w for w,s in parts),1)
                for w,s in parts:
                    self.assertGreater(w,0)
                    self.assertLessEqual(len(s),b)
                self.assertEqual(v,min(sum(w*sum(row[i] for i in s) for w,s in parts) for row in rows))

    def test_impossible_witness(self):
        rows = self.table["retail"]
        for k,value in (("x",["1"]*12),("p",["0"]*32),("net100","-1"),
                        ("x",["0"]*12),("p",["1"]+["0"]*31)):
            a = dict(self.proof["retail"][2])
            a[k] = value
            with self.assertRaises(ValueError):
                confirm(rows,2,a)
        for v in ("2/4","03","0.125",True):
            with self.assertRaises(ValueError):
                fraction(v)

    def test_duplicate_and_fractional(self):
        x = [F(0),F(1),F(1,3),F(1,3),F(1,3)]+[F(0)]*7
        mixes = lottery(x,2)
        self.assertEqual(len(mixes),3)
        for w,s in mixes:
            self.assertEqual(w,F(1,3))
            self.assertEqual(len(s),2)
            self.assertIn(1,s)
        with self.assertRaises(ValueError):
            lottery(x,1)

    def test_primary_allocation(self):
        d = "airline"
        lock = json.loads((self.root/"learned_dev_airline.json").read_bytes())
        inp = json.loads((self.root/"learned_airline.json").read_bytes())
        for change in range(6):
            r = deepcopy(inp)
            if change==0:
                r["seeds"][0]["edge_net100"][0][0] = 1
            if change==1:
                r["seeds"][1]["graph"][0][1] += 1
            if change==2:
                r["links"][0]["gained"] += 1
            if change==3:
                r["tasks"][0]["local"] -= 1
            if change==4:
                r["seeds"][1] = r["seeds"][0]
            if change==5:
                r["usage"][0][0] = False
            with self.assertRaises(ValueError):
                decode(d,lock,r)

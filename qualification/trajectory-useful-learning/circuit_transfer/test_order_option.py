"""Check minima by scanning half-unit payments, Shapley by subset weights."""
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import json
import unittest

import order_option as o


def minimum(v):
    for total in range(2*max(0,v[7]),6*max(1,max(v))+1):
        for a in range(total+1):
            for b in range(total-a+1):
                proposed = (a,b,total-a-b)
                if all(sum(proposed[i] for i in range(3) if m>>i&1)>=2*v[m] for m in range(1,8)):
                    return F(total,2)-v[7]


class Prices(unittest.TestCase):
    def test_intervals(self):
        for vals in product((-1,1),repeat=7):
            v = (0,*vals)
            self.assertEqual(o.budget(v)[0],minimum(v))
        self.assertEqual(o.budget([0,0,0,1,0,1,1,1])[0],F(1,2))

    def test_folds(self):
        r = json.loads(Path(__file__).with_name("order_option.json").read_bytes())
        self.assertEqual(r,o.report())
        self.assertFalse(r["eligible"] or r["paid"])
        for k,value in r["methods"].items():
            for name,total in value["one_owner_exit"].items():
                score = 0
                for key,v in value["folds"].items():
                    choices = [n for n in o.NAMES if n!=key.split("/")[1]]
                    mask = sum(1<<i for i,n in enumerate(choices) if n!=name)
                    score += v["hits"][mask]-v["hits"][0]
                self.assertEqual(score,total)
            for d in value["folds"].values():
                net = [n-d["hits"][0] for n in d["hits"]]
                self.assertEqual(minimum(net),F(d["subsidy"]))
                self.assertEqual(d["changed"][0]-d["changed"][1],net[7])
                for i,b in enumerate(o.BITS):
                    num = sum((net[m|b]-net[m])*(1 if m.bit_count()==1 else 2)
                              for m in range(8) if not m&b)
                    self.assertEqual(d["shapley_sixths"][i],num)
                self.assertEqual(min(net[m] for m in range(8) if m.bit_count()>=2),d["worst"])
        main = r["methods"]["0/2"]["total"]
        self.assertEqual(main["changed"],[23,13])
        self.assertEqual(main["worst"],-22)
        self.assertEqual(main["price"],"1/3867")
        self.assertEqual(r["methods"]["2/1"]["total"]["worst"],4)

    def test_same_baseline(self):
        a = o.load()
        k = "retail/gpt"
        x = bytearray.fromhex(a[k]["success"]["2/1"])
        x[0] ^= 1
        a[k]["success"]["2/1"] = x.hex()
        with self.assertRaises(ValueError):
            o.analyze(a,"0/2")


if __name__=="__main__":
    unittest.main()

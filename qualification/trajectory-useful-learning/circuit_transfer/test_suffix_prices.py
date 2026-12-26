from fractions import Fraction as F
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import suffix_prices as p


class Price(unittest.TestCase):
    def test_both_bounds(self):
        x = {"lo":(-2,0,-3),"hi":(1,0,1)}
        r = p.interval(x,F(1))
        self.assertEqual((r["min"],r["max"]),(F(2,3),F(1)))
        x["hi"]=(1,1,1)
        self.assertFalse(p.interval(x,F(1))["feasible"])

    def test_invariant(self):
        self.assertFalse(p.interval({"x":(0,1,0)},F(1))["feasible"])
        self.assertTrue(p.interval({"x":(0,0,0)},F(1))["feasible"])

    def test_paired_bits(self):
        with self.assertRaises(ValueError):
            p.bits(dict(before=0,new="1"*32,changed="0"*32))
        with self.assertRaises(ValueError):
            p.bits(dict(before=0,new="0"*32,changed="1"*31))

    def test_different_file(self):
        with TemporaryDirectory() as td:
            f = "suffix_joint.json"
            (Path(td)/f).write_bytes(b"{}")
            with self.assertRaises(ValueError):
                p.read(Path(td),f)

    def test_claim(self):
        d = json.loads(Path(__file__).with_name("suffix_prices.json").read_bytes())["joint"]["colon"]
        self.assertEqual(d["minimum_floor_at_alpha_one"]["4"]["floor"],"41/44")
        self.assertEqual(d["groupwise"]["1"]["1"]["min"],"29/8")
        self.assertEqual(sum(map(F,d["matched_alpha_beta_one"].values())),127)

    @unittest.skipUnless(os.getenv("EDITS"),"six fixed files")
    def test_public(self):
        v = p.main(Path(os.environ["EDITS"]))
        self.assertEqual(json.loads(json.dumps(v,default=str)),
                         json.loads(Path(__file__).with_name("suffix_prices.json").read_bytes()))

    @unittest.skipUnless(os.getenv("EDITS"),"six fixed files")
    def test_exact_floor_against_grid(self):
        for method in p.ARMS:
            d = p.read(Path(os.environ["EDITS"]),"suffix_"+method+".json")
            for f in p.MARKS:
                a,b = F(1),F(4)
                m = p.minimum_floor(d,f,a,b)
                for j in range(21):
                    floor = F(j,20)
                    vals = []
                    for k in p.KEYS:
                        # All four boundary points plus one interior point.
                        for q,r in [(floor,floor),(1,floor),(floor,1),(1,1),
                                    ((1+floor)/2,(2+floor)/3)]:
                            old,new = (p.point(d[k][f+w],f,q,r) for w in ("","_guard"))
                            c,h,n = (v-u for u,v in zip(old,new))
                            vals.append(c-a*h-b*n)
                    self.assertEqual(min(vals)>=0,floor>=m["floor"])

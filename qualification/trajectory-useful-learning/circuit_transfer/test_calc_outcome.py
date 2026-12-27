from fractions import Fraction as F
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import calc_outcome as c


class Check(unittest.TestCase):
    def test_source(self):
        x = [F(3),F(5),F(10)]
        text = "<<3+5=8>><<3*5+10=25>><<25/5=5>>"
        plan = c.derive(text,x,F(5))
        self.assertEqual(plan,[["*",["x",0],["x",1]],["+",["r",0],["x",2]],["/",["r",1],["x",1]]])
        self.assertEqual(c.perform(plan,x)[0],"5")
        self.assertEqual(c.perform(plan,[F(1),F(0),F(5)])[1][-1],["/","5","0","invalid"])
        for bad in ("<<3+5=7>>","<<3**5=243>>","<<3/0=2>>","<<3-3=0>>","<<3+5=8>><<8/5=1>>"):
            with self.assertRaises(ValueError):
                c.derive(bad,x,F(8))

    def test_policy(self):
        for row in ((166,"shared",165,1),(166,"shared",1,0),(166,"local",1,1),
                    (166,"drop3",1,1),(166,"shared",-5,-1),(166,"human",1,1),
                    (166,"silent",2,2),(166,"combined",-8000,-1)):
            with self.assertRaises(ValueError):
                c.allowed(*row)
        c.allowed(166,"combined",-1,-1)
        c.allowed(166,"drop1",1,1)

    def test_log(self):
        for plan in ([["/",["x",1],["x",0]]],[["-",["r",0],["c",2]]],
                    [["+",["x",0],["c",999]]],[["*",["x",False],["c",3]]]):
            with self.assertRaises(ValueError):
                c.perform(plan,[F(3)])

    def test_exact(self):
        self.assertEqual(c.price([(2,3),(-1,-2)]),["1/2","2/3"])
        self.assertIsNone(c.price([(-1,0)]))
        self.assertEqual(c.price([(0,4)]),["0","0"])
        self.assertEqual(c.price([(2,0)]),["0","inf"])
        self.assertIsNone(c.price([(1,3),(-1,-2)]))

    def test_edited(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)/"record"
            path.write_text('{"calls":1}')
            h = c.sha256(path.read_bytes()).hexdigest()
            self.assertEqual(c.locked(path,h)["calls"],1)
            path.write_text('{"calls":2}')
            with self.assertRaises(ValueError):
                c.locked(path,h)

    def test_receipt(self):
        d = json.loads(Path(__file__).with_name("calc_outcome.json").read_bytes())
        self.assertEqual(d["contrasts"]["shared-local"]["change"],[24,2,298])
        self.assertEqual(d["contrasts"]["shared-local"]["all_owners"],["0","4/107"])
        self.assertEqual(d["optimal"]["combined"],["0","67/5122"])
        self.assertEqual(d["models_only"]["modal"],["1/141","29/3314"])
        self.assertIsNone(d["contrasts"]["combined-human"]["all_owners"])
        self.assertEqual([r["without"][0] for r in d["withdrawals"]],[30,32,34,26])
        self.assertEqual([sum(r["with_minus_without"][j] for r in d["withdrawals"]) for j in range(3)],[25,7,182])
        self.assertFalse(d["production"] or d["settlement"])

    @unittest.skipUnless(all(k in os.environ for k in ("ARITHMETIC_ROOT","CALC_SEALS","CALC_BASE")),"public fixtures")
    def test_full(self):
        z = c.report(*(Path(os.environ[k]) for k in ("ARITHMETIC_ROOT","CALC_SEALS","CALC_BASE")))
        self.assertEqual(c.encode(z)+b"\n",Path(__file__).with_name("calc_outcome.json").read_bytes())

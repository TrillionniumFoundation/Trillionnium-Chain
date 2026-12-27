from fractions import Fraction as F
from itertools import permutations
import json
import os
from pathlib import Path
import unittest
import calc_credit as c


class Credit(unittest.TestCase):
    def test_ranking(self):
        cases = 0
        for i in range(4):
            for n in range(5):
                for order in permutations(range(4),n):
                    values = {k:(int((k+i)%2==0),10-2*k) for k in order}
                    game = {m:values.get(c.joined(order,m,i),(0,0)) for m in c.masks(i)}
                    self.assertEqual(c.ranked(order,i,values),c.enumerate_credit(game,i))
                    cases += 1
        self.assertEqual(cases,260)

    def test_negative(self):
        z = c.ranked([1,2,0],0,{1:(0,2),2:(1,4),0:(0,1)})
        self.assertEqual(z[1],[F(-1,2),F(-1,2)])
        self.assertEqual(z[2],[F(1,2),F(3,2)])
        self.assertEqual(c.join(z),[0,1])

    def test_cost_ties(self):
        self.assertEqual(c.best({3:0,4:0,8:0}),4)
        self.assertEqual(c.best({1:F(-1),0:0}),0)
        self.assertEqual(c.price([35,4160,3954],True),10246)

    def test_hidden(self):
        # A source first loses, then wins when it is no longer observed.
        def row(gain):
            m = {k:((gain if k&2 else 1),1,k.bit_count()) for k in c.masks(0)}
            return [(m,None,{k:0 for k in m})]
        a = [row(1),row(0),row(3),row(2),row(2),row(2)]
        b = [row(1),row(0),row(0),row(0),row(0),row(0)]
        self.assertEqual(c.route(a,0,"explore",False),c.route(b,0,"explore",False))
        self.assertNotEqual(c.route(a,0,"logged",False)[0],c.route(b,0,"logged",False)[0])
        self.assertEqual(c.route(a,0,"refresh",False)[0][4],14)

    def test_frozen(self):
        d = json.loads(Path(__file__).with_name("calc_credit.json").read_bytes())
        self.assertEqual(c.join([list(map(F,y)) for y in d["by_source"]]),[22,298])
        for k in ("correct_only","with_cost"):
            self.assertEqual([name for name,r in d[k].items() if r["passes"]],["oracle"])
        self.assertEqual(d["with_cost"]["explore"]["additional"],[2901,0])
        self.assertEqual(d["with_cost"]["logged"]["additional"],[5102,1855])
        self.assertEqual(d["correct_only"]["open"]["counts"],[35,4160,3954])
        self.assertFalse(d["settlement"] or d["production"])

    @unittest.skipUnless(all(os.getenv(k) for k in ("ARITHMETIC_ROOT","CALC_SEALS","CALC_BASE")),"frozen public files")
    def test_all(self):
        d = c.report(*(Path(os.environ[k]) for k in ("ARITHMETIC_ROOT","CALC_SEALS","CALC_BASE")))
        self.assertEqual(c.encode(d)+b"\n",Path(__file__).with_name("calc_credit.json").read_bytes())

import json
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import unittest

from history_signal import mix,points,risk,run,solve


class Signal(unittest.TestCase):
    def test_grid(self):
        for a,b,q,r,c,d in product((2,5),(2,7),range(5),range(5),(0,1,9),(0,2)):
            if q+r<4:
                continue
            q,r=F(q,4),F(r,4)
            costs={"A":(0,b),"B":(a,0),"C":(a,1),"D":(3,b)}
            result=solve(costs,q,r,c,d)
            self.assertEqual(result["compared"],20)
            self.assertEqual(result["value"]<F(a*b,a+b),b*c+a*d<a*b*(q+r-1))
            for x,y in product((q,1),(r,1)):
                endpoints={"buy":(a*(1-x)+c,b*(1-y)+d),"logged":(0,b),"self":(a,0)}
                self.assertLessEqual(max(risk(endpoints,result["mix"])),result["value"])

    def test_threshold(self):
        costs={"A":(0,6),"B":(3,0)}
        for c in (F(1),F(2),F(4)):
            r=solve(costs,1,1,c,c)
            self.assertEqual(r["value"],min(c,F(2)))
            self.assertEqual("buy" in r["mix"],c<2)
        self.assertEqual(mix((0,6),(3,0),F(1,3)),(2,2))

    def test_refuse(self):
        for costs in ({"A":(0,6),"B":(3,0),"C":(1,1)},{"A":(0,0),"B":(1,2)}):
            with self.assertRaises(ValueError):
                solve(costs,1,1)
        with self.assertRaises(ValueError):
            points({"logged":{"foo":[0]*4},"self":{"bar":[0]*4}},1)
        with self.assertRaises(ValueError):
            run(b"{}")

    def test_actual_endpoints(self):
        results=json.loads(Path(__file__).with_name("history_signal.json").read_bytes())["results"]
        for k,a,b in (("1",205,151),("2",352,360)):
            for actual in results[k]["panel"].values():
                q,r=map(F,actual["quality"])
                c,d=map(F,actual["costs"])
                labels=actual["labels"]
                self.assertEqual(labels,["bp/bp","bp/softmax"])
                expected=solve({labels[0]:(0,b),labels[1]:(a,0)},q,r,c,d)
                self.assertEqual(actual["compared"],380)
                actual["compared"]=6
                self.assertEqual(actual,json.loads(json.dumps(expected,default=str)))

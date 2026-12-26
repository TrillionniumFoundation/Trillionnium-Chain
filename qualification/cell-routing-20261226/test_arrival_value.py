from copy import deepcopy
from fractions import Fraction as F
from pathlib import Path
from random import Random
import json
import os
import unittest

from arrival_value import (INPUT,capacity,frontier,intervals,read,reconcile,report,solve,traces)


class Arrival(unittest.TestCase):
    def test_lines(self):
        self.assertEqual(frontier([(0,2),(2,3),(3,3),(4,4),(5,6),(5,7)]),[(0,2),(5,7)])
        score = [m.bit_count() for m in range(16)]
        cost = [4*i for i in score]
        a = intervals(score,cost)
        self.assertEqual([q["low"] for q in a],["1","3/4","1/2","1/4","0"])
        self.assertEqual(capacity([1]*16,cost),[(0,96)])

    def test_reference(self):
        random = Random(52851)
        for _ in range(4):
            score = [random.randrange(25) for j in range(16)]
            cost = [sum(10+k for k in range(4) if j>>k&1) for j in range(16)]
            points = capacity(score,cost)
            for j in range(34):
                price = F(j,7)
                best = max((y-price*x,-x) for x,y in points)
                direct = solve(score,cost,price=price)[0]
                self.assertEqual(best,tuple(24*v for v in direct))

    @unittest.skipUnless(os.environ.get("PUBLIC_ARRIVAL"),"set PUBLIC_ARRIVAL for the panel")
    def test_frozen(self):
        root = Path(os.environ["PUBLIC_ARRIVAL"])
        r = report(root)
        self.assertEqual(r,json.loads(Path(__file__).with_name("arrival_value.json").read_text()))
        self.assertEqual(r["expect_minus"]["all"]["exact"]["total"],408)
        self.assertEqual(r["expect_minus"]["all"]["perfect"]["total"],-9)
        self.assertEqual(r["oracle"]["exact"]["loss24"],368)

    @unittest.skipUnless(os.environ.get("PUBLIC_ARRIVAL"),"set PUBLIC_ARRIVAL for the panel")
    def test_changes(self):
        root = Path(os.environ["PUBLIC_ARRIVAL"])
        args = [read(root,k) for k in INPUT]
        data = reconcile(*args)
        for i,path in [(0,("observations","3","bytes")),(1,("rows","2","seen")),
                       (2,(1,"program","runs",0,"size")),(3,("parts",2,"values"))]:
            changed = deepcopy(args)
            part = changed[i]
            for k in path[:-1]:
                part = part[k]
            part[path[-1]] += 1
            with self.assertRaises(ValueError):
                reconcile(*changed)
        args[0]["dp"]["expect"]["choices"][0][3] ^= 1
        with self.assertRaises(ValueError):
            traces(data["requests"],data["bytes"],args[0])


if __name__=="__main__":
    unittest.main()

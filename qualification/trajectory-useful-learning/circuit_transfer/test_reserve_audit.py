from fractions import Fraction as Q
from itertools import product
import json
from pathlib import Path
import unittest

from reserve_audit import PRIMARY,measures,verify_history
from reserve_price import prices


class TestReserveAudit(unittest.TestCase):
    def test_intersection(self):
        roots={Q(0)}|{Q(r,n) for r in range(-2,3) for n in range(-2,3) if n and r*n>=0}
        grid=sorted(roots)
        points=roots|{(a+b)/2 for a,b in zip(grid,grid[1:])}|{max(roots)+1}
        for r,n,u,m in product(range(-2,3),repeat=4):
            a=prices((("a",r,n),("b",u,m)))
            def valid(x):
                return r>x*n and u>x*m
            self.assertEqual(a["feasible"],any(map(valid,points)))
            self.assertEqual(a["fifth"],valid(Q(1,5)))
            if a["feasible"]:
                self.assertTrue(valid(a["witness"]))
                self.assertEqual(a["low_inclusive"],valid(a["low"]))
                if a["high"] is not None:
                    self.assertFalse(valid(a["high"]))
        with self.assertRaises(ValueError):
            prices([("positive",True,2)])

    def test_counts(self):
        d=dict(full="1/2",tools="1/2",reply="1/2",binary="3/4",hits=2,right_tool=1,
               false_tool=1,miss=0,wrong_name=1,called=3,fifths=2)
        measures(d,4,2,1)
        for k in ("hits","right_tool","false_tool","miss","wrong_name","called","fifths"):
            with self.assertRaises(ValueError):
                measures({**d,k:d[k]+1},4,2,1)
        with self.assertRaises(ValueError):
            measures(d,4,2,2)

    def test_history(self):
        row=dict(fifths=3,calls=2,correct=1,false=1,wrong=0,miss=1,hits=2,episodes=2,
                 losing=1,positive=1,floor=-1,gap=2,oracle=5,foregone=0,foregone_hits=0)
        verify_history(row,"both",4,2,2)
        for k,v in (("gap",0),("floor",-3),("oracle",6),("positive",2),("foregone",1),("miss",0)):
            with self.assertRaises(ValueError):
                verify_history({**row,k:v},"both",4,2,2)

    def test_archive(self):
        r=json.loads(Path(__file__).with_name("reserve_check.json").read_bytes())
        self.assertEqual([r[k] for k in ("files","static_rows","online_rows")],[40,1440,1296])
        m=r["panels"][PRIMARY]
        self.assertEqual(m["static"]["joint"]["low"],"33/491")
        self.assertEqual(m["static"]["joint"]["high"],"68/869")
        self.assertFalse(m["forward"]["groups"]["service_issue_o4"]["feasible"])
        self.assertEqual(m["forward"]["feedback"]["after_fifth"],"-446")
        for row in r["panels"].values():
            for k in ("forward","reverse"):
                self.assertFalse(row[k]["joint"]["feasible"])
                self.assertLess(Q(row[k]["feedback"]["after_fifth"]),0)

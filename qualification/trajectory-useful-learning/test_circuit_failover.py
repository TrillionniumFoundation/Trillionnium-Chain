import copy
import unittest
from fractions import Fraction as F
from random import Random

from circuit_failover import OWNER,analyze,table,project,price,reserve
from circuit_lottery import solve


def star():
    # A single useful donor per owner, and the reverse edge has half the benefit.
    rows=[[12]*15 for _ in OWNER]
    rows[0][2]=6
    rows[1][2]=9
    return rows


class Costs(unittest.TestCase):
    def test_shapes(self):
        rows=star()
        for x in (-1,True,1.5,2**128):
            rows[0][0]=x
            with self.assertRaises(ValueError):
                table(rows)
        with self.assertRaises(ValueError):
            table(star()[:-1])

    def test_fallback_beats_forced(self):
        row=star()[0]
        self.assertEqual(project(row,1,7,0),(6,2,3))
        self.assertEqual(project(row,1,7,2),(12,1,1))
        self.assertEqual(project(row,1,7,1),(6,2,3))
        g=table(star())
        self.assertEqual(len(g),2401)
        self.assertEqual(g[(3,3,4,8)],(9,6,3,9,9))
        self.assertEqual(g[(7,7,4,8)],g[(3,3,4,8)])

    def test_exact_budget(self):
        x=analyze(star())
        self.assertEqual([v["count"] for v in x.values()],[1,13,79,295,754,1402,1996,2320,2401])
        self.assertEqual(min(x["1"]["robust"]["gain"]),0)
        self.assertEqual(min(x["2"]["robust"]["gain"]),3)

    def test_randomization(self):
        games=table(star())
        for b,v in ((0,0),(1,2),(2,3),(8,3)):
            doc=solve(games,b)
            self.assertEqual(price(games,b,doc),v)
        doc=solve(games,1)
        self.assertEqual(sorted(F(x["weight"]) for x in doc["policy"]),[F(1,3),F(2,3)])
        for key,val in [("value","1"),("donor",["0","0","1","0"]),("policy",[])]:
            bad=copy.deepcopy(doc)
            bad[key]=val
            with self.assertRaises(ValueError):
                price(games,1,bad)
        with self.assertRaises(ValueError):
            price(games,0,doc)

    def test_coalition(self):
        rows=[[99]*15 for _ in OWNER]
        rows[0][6]=35
        g=table(rows)
        self.assertEqual(g[(7,2,4,8)],(64,64,0,0,64))
        self.assertEqual(price(g,8,solve(g,8)),0)

    def test_general(self):
        rng=Random(109)
        for _ in range(3):
            rows=[[rng.randrange(2**79) for _ in range(15)] for _ in OWNER]
            games=table(rows)
            prev=F(0)
            for b in (1,2,4,7,8):
                answer=solve(games,b)
                self.assertLessEqual(len(answer["policy"]),4)
                value=price(games,b,answer)
                self.assertGreaterEqual(value,prev)
                self.assertGreaterEqual(value,max(min(row) for m,row in games.items() if reserve(m)<=b))
                prev=value

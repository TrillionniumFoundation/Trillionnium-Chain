from fractions import Fraction as F
from itertools import product
from math import factorial
from random import Random
import unittest

from four_host import FULL,choose,game,frontier,wire


class Attribution(unittest.TestCase):
    def test_tie_priority(self):
        for t in (1,2,4,8):
            self.assertEqual(choose([3]*15,t,FULL),t)
        row = [9]*15
        row[2] = row[4] = row[6] = 0
        self.assertEqual(choose(row,1,FULL),3)

    def test_subsets(self):
        gen = Random(604)
        for _ in range(12):
            loss = [gen.randrange(20) for _ in range(15)]
            for i,optional in product(range(4),[False,True]):
                credit,proof = game(loss,i,optional)
                def read(mask):
                    a = choose(loss,1<<i,mask) if optional else mask
                    return loss[a-1]
                for j in range(4):
                    result = 0
                    for mask in range(1,16):
                        if mask&(1<<i) and not mask&(1<<j):
                            k = mask.bit_count()-1
                            result += factorial(k)*factorial(2-k)*(read(mask)-read(mask|(1<<j)))
                    self.assertEqual(result,credit[j])
                    if optional:
                        self.assertGreaterEqual(result,0)

    def test_prices(self):
        gen = Random(97)
        for _ in range(6):
            loss = [[gen.randrange(10) for _ in range(15)] for j in range(4)]
            all_rows = frontier(loss)
            for opt in all_rows:
                candidates = [F(opt["low"])]
                if opt["high"] is not None and F(opt["high"])>=0:
                    candidates.append(F(opt["high"]))
                for price in candidates:
                    cost = lambda row:F(row["loss"])+price*row["degree"]
                    self.assertEqual(cost(opt)==min(map(cost,all_rows)),opt["viable"])

    def test_identical_members(self):
        loss = [[1]*15 for _ in range(4)]
        q = frontier(loss)
        self.assertTrue(all(r["viable"] for r in q))
        self.assertTrue(all(F(r["low"])==0 for r in q))
        self.assertEqual(q[0]["high"],None)
        self.assertTrue(all(F(r["high"])==0 for r in q[1:]))

    def test_no_silent_drop(self):
        with self.assertRaises(ValueError):
            wire({},dict(setup=[dict(rank=j,rows=1) for j in range(3)]),{})

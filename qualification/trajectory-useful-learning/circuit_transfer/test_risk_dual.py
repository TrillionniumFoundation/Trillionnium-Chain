from fractions import Fraction as Q
from itertools import product, combinations_with_replacement
import unittest

from risk_dual import check_rows, grid, inner, dual, lower, upper, verify


class Certificate(unittest.TestCase):
    def test_lines(self):
        # All unordered sets with repetition of four lines through pairs from {-1,0,1}.
        for lines in combinations_with_replacement(product(range(-1,2),repeat=2),4):
            a,b = zip(*lines)
            v,t = inner(a,b)
            points = {0,1}
            for x,y in lines:
                for u,w in lines:
                    if y-x != w-u:
                        s = Q(u-x,y-x-w+u)
                        if 0 <= s <= 1:
                            points.add(s)
            def evaluate(s):
                return min(x*(1-s)+y*s for x,y in lines)
            self.assertEqual(v, max(map(evaluate,points)))
            self.assertEqual(v,evaluate(t))
            self.assertTrue(0<=t<=1)

    def setUp(self):
        # Sorted route groups 32 and 77 of the six-query public replay.
        base = [0]*5+[60]+[0]*6
        first = [0,0,20,23,0,7,0,0,0,10,0,0]
        self.old = grid([base,base])
        self.new = grid([base,first])
        self.claim = dict(worst="-1807/10000",endpoint="-407/3000",witness=[[0,7],[1,3]],
                          ties=1,wins=0,losses=1,pooled=str(upper(self.old,self.new,[[0,1],[1,1]])/12000))

    def test_tight(self):
        r = verify(self.old,self.new,60,self.claim)
        self.assertTrue(r["strict"])
        self.assertEqual(r["cert"],["807/250"]*12)
        self.assertEqual(r["fractional"],12)

    def test_bad_bound(self):
        v,proof = dual(self.old,self.new)
        for bad in ([3]*12,[4]*12,proof[:-1],[100]*12, [3.228]*12):
            with self.assertRaises(ValueError):
                lower(self.old,self.new,bad,v)
        with self.assertRaises(ValueError):
            lower(self.old,self.new,proof,v+Q(1,1<<64))
        with self.assertRaises(ValueError):
            lower(self.old,[x[:-1] for x in self.new],proof,v)

    def test_bad_witness(self):
        for weights in ([],[[1,1]],[[0,7],[1,2]],[[0,0],[1,1]],[[1,True]],[[1,2],[1,1]],[[2,1]]):
            with self.assertRaises(ValueError):
                verify(self.old,self.new,60,dict(self.claim,witness=weights))

    def test_missing_atoms(self):
        for row in ([0]*11,[0]*11+[60],[True]+[0]*10+[59],[60,-1,1]+[0]*9,[59]+[0]*11):
            with self.assertRaises(ValueError):
                check_rows([row],60)

from fractions import Fraction as F
from itertools import product
from math import comb
from pathlib import Path
import json
import unittest

import batch_bound as b


def brute(laws,size,k,width,right):
    def single(law):
        return [sum(w*comb(size,i)*r**i*(1-r)**(size-i) for w,r in law)
                for i in range(size+1)]
    dist = [single(law) for law in laws]
    price = tail = F(0)
    for counts in product(range(size+1),repeat=len(laws)):
        mass = F(1)
        for row,n in zip(dist,counts):
            mass *= row[n]
        value = sum(counts)
        tail += mass*((value>=k)==right)
        price += mass*max(0,width+(value-k if right else k-1-value))/width
    return price,tail


class Bounds(unittest.TestCase):
    def test_dominance(self):
        p,d = F(3,5),F(1,5)
        edge = [(F(1,2),p-d),(F(1,2),p+d)]
        fixed = [(F(1),p)]
        tilted = [(F(1,3),p-d),(F(2,3),p+d/2)]
        for m,n in ((2,2),(3,3)):
            for k in range(1,m*n+1):
                for right,width in product((False,True),(1,2)):
                    lo,hi = b.envelope(m,n,p,d,k,width,right)
                    reference,_ = brute([edge]*m,n,k,width,right)
                    self.assertLessEqual(lo,reference)
                    self.assertGreaterEqual(hi,reference)
                    other,tail = brute([fixed,tilted]+[edge]*(m-2),n,k,width,right)
                    self.assertLessEqual(tail,other)
                    self.assertLessEqual(other,reference)

    def test_decisions(self):
        # Every full approval implies some retained approval. All retained imply full.
        for signs in product(range(4),repeat=4):
            for k in range(5,10):
                parts = [sum(signs)-i>=k for i in signs]
                full = sum(signs)>=-(-4*k//3)
                if full:
                    self.assertTrue(any(parts))
                if all(parts):
                    self.assertTrue(full)

    def test_record(self):
        x = json.loads(Path(__file__).with_name("batch_bound.json").read_bytes())
        for tag in ("primary","control"):
            row = x[tag]
            self.assertEqual(row["size"]*row["groups"],8192)
            for stem,m in (("false",30),("miss",15)):
                low,high = map(F,row[stem+"_hinge"])
                self.assertTrue(0<=high-low<F(1,10**22))
                self.assertEqual(F(row[stem]),min(F(1),m*high))
            self.assertEqual(row["sufficient"],F(row["false"])<=F(1,1000) and F(row["miss"])<=F(1,20))
        self.assertEqual(b.certify(1),x["control"])
        q = b.c.tail(14,8192,b.c.Q,b.D,b.CUT)
        self.assertGreater(q[0],F(1,1000))
        self.assertEqual(list(map(str,q)),x["control_fixed"]["false"])

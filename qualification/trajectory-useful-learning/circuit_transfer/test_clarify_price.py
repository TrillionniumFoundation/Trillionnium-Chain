from fractions import Fraction as F
from itertools import product
from pathlib import Path
import json
import os
import unittest
import clarify_price as p


def trial(h,w,u,k,q,fee):
    # Explicitly average swapped choices, unknown intent and binary answer noise.
    gain = F(0)
    for count,delta in ((h,0),(w,1),(2*u,None)):
        possibilities = (0,1) if delta is None else (delta,)
        for pick,error in product((0,1),possibilities):
            target = error^pick
            chosen = int(target==pick)-F(2+pick,50)
            fallback = int(target==0)-F(2,50)
            if q-fee>F(51,100):
                fallback = sum(m*(int(answer==target)-F(2+answer,50))
                    for answer,m in ((target,q),(1-target,1-q)))-fee
            gain += count*(chosen-fallback)/(2*len(possibilities))
    return gain/(16*k)


class Prices(unittest.TestCase):
    def test_choices(self):
        for k in (1,3):
            for h in range(2*k+1):
                for w,u in product(range(2*k-h+1),range(k+1)):
                    for q,fee in product((F(1,2),F(61,100),F(9,10),F(1)),(0*p.FEE,p.FEE,F(1))):
                        self.assertEqual(p.value(k,h,w,u,q,fee),trial(h,w,u,k,q,fee))

    def test_condition(self):
        for k in (6,12):
            for h in range(2*k+1):
                for w,u in product(range(2*k-h+1),range(k+1)):
                    self.assertEqual(p.value(k,h,w,u,F(9,10))>0,h>4*w+3*u)
                    self.assertEqual(p.value(k,h,w,u,F(1))>0,h>9*w+8*u)

    def test_omissions(self):
        # Every split between retained and withdrawn families is possible.
        for k in range(2,6):
            for m in range(1,k):
                def all_counts(size):
                    return [(h,w,u) for h in range(2*size+1)
                            for w in range(2*size-h+1) for u in range(size+1)]
                low = {}
                for keep,drop in product(all_counts(k-m),all_counts(m)):
                    key = tuple(map(sum,zip(keep,drop)))
                    low[key] = min(low.get(key,F(1)),p.value(k-m,*keep,F(1)))
                for key,v in low.items():
                    self.assertEqual(v,p.value(*p.worst(k,*key,m),F(1)))

    def test_malformed(self):
        for m in ([[1,1,0],[1,1,0],[1,0,1]],[[0,1,1],[0,1,1],[0,0,2]],
                  [[0,0,1]]*3,[[0,0,False]]*3,[[0,0,-2]]*3,[]):
            with self.assertRaises(ValueError):
                p.counts(m)
        with self.assertRaises(ValueError):
            p.worst(3,1,2,1,3)

    @unittest.skipUnless(os.environ.get("CLARIFY"),"public score file absent")
    def test_remote(self):
        x = p.verify(os.environ["CLARIFY"])
        self.assertEqual(x,json.loads(Path(__file__).with_name("clarify_price.json").read_bytes()))
        self.assertEqual(sum(bool(v["h"]) for v in x["scores"].values()),1)
        self.assertEqual(x["scores"]["1/cone/exposed"]["floor"][1],"0")

"""Paired finite-population checks, including a genuine false crossing of a zero-gain trial."""
from collections import Counter
from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path
from random import Random
import unittest

from paired_review import BARRIER,DEN,ONE,Pair,Pool,Review,benefit,run,update
from paired_paths import balanced,heterogeneous


class Tests(unittest.TestCase):
    def test_support(self):
        for i,j in product(range(16),repeat=2):
            lo,hi = Pair(i,j).bounds()
            self.assertEqual((lo,hi)==(0,0),i==j)
            for goal in range(1,16):
                pair = Pair(i,j,goal.bit_count())
                a,b = pair.bounds()
                self.assertTrue(lo<=a<=pair.see(goal)<=b<=hi)
                self.assertEqual((a,b),tuple(-v for v in Pair(j,i,pair.k).bounds()[::-1]))
        for bad in (True,-1,16,"3"):
            with self.assertRaises(ValueError):
                Pair(bad,0)
        with self.assertRaises(ValueError):
            Pair(0,0,3).see(1)

    def test_tree(self):
        values = [1,0,2,7,0,3,1]
        for k in range(len(values)+1):
            mass = [v if i>=k else 0 for i,v in enumerate(values)]
            counts = Counter(Pool(mass).pop(j) for j in range(sum(mass)))
            self.assertEqual([counts[j] for j in range(len(values))],mass)
        p = Pool(values)
        for i in (6,5,3,2,0):
            self.assertEqual(p.pop(p.mass[1]-1),i)
        with self.assertRaises(ValueError):
            p.pop(0)

    def test_floor(self):
        for m,w in ((0,33),(3,4),(1,257),(777777,777778)):
            for c,x in ((1,1),(1,0),(w,0),(w,w//2),(w,w)):
                bank = (ONE,0,12345678,2**107)
                out = update(bank,m,w,x,c)
                for a,d,v in zip(bank,DEN,out,strict=True):
                    exact = a*(1+(F(x,c)-F(m,w))/d)
                    self.assertLessEqual(v,exact)
                    self.assertLess(exact,v+1)

    def test_decisions(self):
        pairs = [Pair(1,1,1),Pair(1,2,1),Pair(3,9),Pair(0,2,2),Pair(15,7,4)]
        for labels in product((1,2),(1,3,9,15)):
            truth = [4,*labels,3,15]
            delta = sum(p.see(g) for p,g in zip(pairs,truth,strict=True))
            for arm in ("row","largest","weighted","random"):
                calls = []
                def reveal(i):
                    calls.append(i)
                    return truth[i]
                v = run(pairs,reveal,arm,2)
                self.assertEqual(calls,v["visits"])
                self.assertTrue(set(calls)<={1,2} and len(calls)==len(set(calls)))
                self.assertEqual(v["direction"],1 if delta>0 else -1)
        with self.assertRaises(ValueError):
            run([],lambda i:1,"row")
        r = Review([Pair(1,2,1)]*7,True)
        i = r.draw(Random(0))
        for call in (lambda:r.draw(Random(1)),lambda:r.visit((i+1)%7,2),lambda:r.visit(i,3)):
            with self.assertRaises(ValueError):
                call()
        r.visit(i,2)
        with self.assertRaises(ValueError):
            r.visit(i,1)

    def test_false(self):
        pairs = [Pair(1,2,1)]*28
        r = Review(pairs,True)
        rng = Random(842)
        sequence = []
        for i in range(28):
            j = r.draw(rng)
            sequence.append(j)
            r.visit(j,1 if i<14 else 2)
        self.assertEqual((r.threshold,r.exact),(14,-1))
        truth = [1 if i in sequence[:14] else 2 for i in range(28)]
        self.assertEqual(sum(benefit(1,2,g) for g in truth),0)
        v = run(pairs,truth.__getitem__,"weighted",842)
        self.assertEqual((v["limit"],v["direction"]),(14,-1))

    def test_catalog(self):
        prior = json.loads((Path(__file__).parent/"paired_paths.json").read_bytes())
        actual = heterogeneous()
        self.assertEqual(prior["weighted"],json.loads(json.dumps(actual)))
        for entry in prior["balanced"]:
            if entry["half"]<=16:
                self.assertEqual(json.loads(json.dumps(balanced(entry["half"]))),entry)
            self.assertTrue(BARRIER*entry["false"]<=entry["orders"])
        self.assertEqual(balanced(14)["false"],17)

from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path
import unittest
import window_bound as w


def conv(a,b):
    c = [F()]*(len(a)+len(b)-1)
    for i,u in enumerate(a):
        for j,v in enumerate(b):
            c[i+j] += u*v
    return c


def average(rows):
    return [sum(col)/len(col) for col in zip(*rows)]


def distribution(rates):
    law = [F(1)]
    for q in rates:
        law = conv(law,[1-q,q])
    return law


def corner(k):
    return average([distribution([p]*k) for p in (F(1,5),F(3,5))])


class Packing(unittest.TestCase):
    def compare(self,a,b):
        self.assertEqual(sum(a),1)
        self.assertEqual(sum(b),1)
        self.assertEqual(sum(i*p for i,p in enumerate(a)),sum(i*p for i,p in enumerate(b)))
        for k in range(len(a)):
            self.assertLessEqual(sum((i-k)*p for i,p in enumerate(a) if i>=k),
                                 sum((i-k)*p for i,p in enumerate(b) if i>=k))

    def test_concentration(self):
        for m in range(1,8):
            for n in range(1,m+1):
                self.compare(conv(corner(m),corner(n)),conv(corner(m+1),corner(n-1)))

    def test_dependence(self):
        p = F(2,5)
        for n in range(1,6):
            high = corner(n)
            for v in product((F(-1,5),F(0),F(1,10)),repeat=n):
                actual = average([distribution([p+sign*r for r in v]) for sign in (-1,1)])
                self.compare(actual,high)

    def test_grid(self):
        rows = w.schedule()
        self.assertEqual(len(rows),225)
        for i in range(15):
            kept = [sum(r[:i]+r[i+1:]) for r in rows]
            self.assertEqual(sum(kept),114688)
            self.assertEqual(max(kept),512)
        bad = [r.copy() for r in rows]
        for k in (1,2):
            bad[k][0] += 5 if k==1 else -5
        with self.assertRaises(ValueError):
            w.check_grid(bad)

    def test_proof(self):
        record = w.proof()
        self.assertEqual(record,json.loads(Path(__file__).with_name("window_bound.json").read_bytes()))
        self.assertGreater(F(record["power"]),F(97,100))
        self.assertLess(F(record["formal"]),F(1,1000))
        self.assertGreater(F(record["shared_false_floor"]),F(17,100))
        self.assertGreater(F(record["shared_miss_floor"]),F(41,100))

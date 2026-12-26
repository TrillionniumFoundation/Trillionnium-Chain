from copy import deepcopy
from fractions import Fraction
from math import comb
import unittest

from forward_reader import load, read
from power_limit import minimum, oracle


class Followup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = load()

    def test_all_settings(self):
        d = read(self.record)
        self.assertEqual(len(d["candidates"]),96)
        self.assertEqual(sum(g["n"] for g in d["groups"].values()),12288)
        self.assertEqual(d["groups"]["half"]["mean"],115)
        self.assertEqual(d["groups"]["boundary"]["mean"],2)
        self.assertEqual(d["groups"]["half"]["direction_unresolved"],1251)

    def test_count_and_cost(self):
        r = deepcopy(self.record)
        r["cases"].pop()
        with self.assertRaises(ValueError):
            read(r)
        for change in ([0,8,1,24,0,1,80],[1,3,1,24,0,1,80],
                       [0,256,0,8,0,-1,24],[0,256,1,32,0,0,24]):
            r = deepcopy(self.record)
            r["cases"][0]["streams"][0] = change
            with self.assertRaises(ValueError):
                read(r)

    def test_label_reference(self):
        r = deepcopy(self.record)
        r["cases"][0]["direction_reference"]["rows"] += 0.1
        with self.assertRaises(ValueError):
            read(r)

    def test_fractional_cut(self):
        q = Fraction(1,8)
        for n in (8,64,240):
            k,w,power = oracle(n,q)
            for rate, expected in ((q,Fraction(1,640)),(q/2,power)):
                value = sum((w if s==k else 1)*comb(n,s)*rate**s*(1-rate)**(n-s)
                            for s in range(k+1))
                self.assertEqual(value,expected)

    def test_grid_minimum(self):
        cases = [r for r in self.record["cases"] if r["name"]=="half"]
        for r in cases:
            q = r["q0"]
            self.assertLess(oracle(256,q)[2],Fraction(57,100))
            size = minimum(q,8)
            self.assertGreaterEqual(oracle(size,q)[2],Fraction(19,20))
            self.assertLess(oracle(size-8,q)[2],Fraction(19,20))


if __name__=="__main__":
    unittest.main()

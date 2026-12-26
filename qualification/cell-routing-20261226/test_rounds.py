from fractions import Fraction as F
from itertools import product
import os
from pathlib import Path
import unittest

from rounds import attempt,costs,inequalities,pooled,prefixes,summarize


class Rounds(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(os.environ["PUBLIC_ROUNDS"])
        cls.out = summarize(cls.root)
        cls.doc,_,_ = costs(cls.root)

    def test_accounting(self):
        d = self.out
        self.assertEqual((d["all_cases"],len(d["passed"])),(24,4))
        self.assertEqual(sum(x["online"] for x in d["passed"]),2)
        self.assertEqual(d["reserved_slack"],96089)
        self.assertEqual(d["full_comparison_bytes"],32160082)

    def test_forecast(self):
        self.assertEqual(prefixes([3,6,2,2],1,6,3,15),(2,3))
        with self.assertRaises(ValueError):
            prefixes([3,6],1,5,3,15)
        with self.assertRaises(ValueError):
            prefixes([3,6],1,6,3,2)

    def test_claims(self):
        r = self.doc["methods"][0]
        with self.assertRaises(ValueError):
            inequalities(dict(r,projected=dict(r["projected"],passes=[100])),
                         self.doc["reference"]["objective"])
        with self.assertRaises(ValueError):
            inequalities(dict(r,integer_limit=2**53),self.doc["reference"]["objective"])

    def test_weighted(self):
        result = self.out["pooled_retries"]
        self.assertEqual(result["worst_completion"],"3647/4000")
        self.assertFalse(result["worst_meets_95"])
        self.assertTrue(result["iid_meets_95"])
        for i,j in product(range(14),range(5)):
            self.assertEqual(i*8374+j*33330<=96089,i+4*j<=11)
        for q in (F(0),F(1,2000),F(1,1765),F(1,1000)):
            d = pooled(936,26,96089,8374,33330,q)
            a,b,c = map(F,d["law"])
            self.assertEqual(a+b+c,1)
            self.assertEqual(b*12/947,q)
            self.assertEqual(c*3/28,q)
            self.assertEqual(d["worst_meets_95"],q<=F(1,1765))

    def test_independent_count(self):
        # One required early success, one final. All 15 latent bits are equiprobable.
        success = 0
        for bits in product(range(2),repeat=15):
            if 1 in bits[:12] and 1 in bits[12:]:
                success += bits[:12].index(1)+4*bits[12:].index(1)<=11
        d = pooled(1,1,96089,8374,33330,F(1,2))
        self.assertEqual(d["iid_success"],success/2**15)
        self.assertEqual(attempt(2,1,F(1,2))["independent"],.5)

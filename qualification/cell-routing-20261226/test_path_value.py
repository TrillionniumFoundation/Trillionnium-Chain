from copy import deepcopy
from fractions import Fraction as F
from itertools import permutations
from math import factorial
import os
from pathlib import Path
from random import Random
import unittest

from path_value import LOCK,PEERS,read,keys,allocate,validate,gains,summarize


class Paths(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.docs = [read(Path(os.environ["PUBLIC_ROUTES"]),name) for name in LOCK]
        validate(*cls.docs)

    def test_subsequence_formula(self):
        rng = Random(52829)
        for path in ["012","120","201","0123","21034"]:
            values = {}
            for bits in range(1<<len(path)):
                p = "".join(c for j,c in enumerate(path) if bits&(1<<j))
                values[p] = F(rng.randrange(-19,20),rng.randint(1,5))
            m = allocate(values,path)
            n = len(path)
            for i,c in enumerate(path):
                expected = F(0)
                for b in range(1<<n):
                    if b&(1<<i):
                        continue
                    w = b.bit_count()
                    p = "".join(k for j,k in enumerate(path) if b&(1<<j))
                    q = "".join(k for j,k in enumerate(path) if b&(1<<j) or i==j)
                    expected += (values[q]-values[p])*F(factorial(w)*factorial(n-1-w),factorial(n))
                self.assertEqual(expected,m["ordered_shapley"][c])

    def test_last_overwrite(self):
        v = {p:F(int(p[-1])+1) for p in keys("012")}
        v[""] = F(0)
        m = allocate(v,"210")
        self.assertEqual(m["prefix"]["2"],3)
        self.assertEqual(m["withdraw"]["2"],0)
        self.assertEqual(m["prefix"]["0"],-1)
        self.assertEqual(sum(m["ordered_shapley"].values()),1)

    def test_all_paths(self):
        rows = self.docs[0]["results"]
        for metric in ("balanced","matched","perfect"):
            s = summarize(rows,metric)
            for c in ("prefix","ordered_shapley"):
                self.assertEqual(sum(map(F,s["contributions"][c])),F(s["average_gain"]))
            for j,p in enumerate(permutations("012")):
                total = F()
                for i,row in enumerate(rows):
                    names = PEERS.replace(str(i),"")
                    path = "".join(names[int(k)] for k in p)
                    total += gains(row["pooled"]["empty"],row["per"][path],metric)
                self.assertEqual(total,F(s["aligned"][j]))

    def test_changes(self):
        for i in range(5):
            a,b = deepcopy(self.docs)
            if i==0:
                a["results"][2]["per"]["20"] = [1,0,19]
            if i==1:
                a["results"][1]["pooled"]["mean1"][0] = False
            if i==2:
                a["hashes"]["0"] = a["hashes"]["1"]
            if i==3:
                a["bytes"]["frame"] += 1
            if i==4:
                b["transport"]["device_runs"] = 1
            with self.assertRaises(ValueError):
                validate(a,b)

    def test_mixture(self):
        for price in [(1,0,0),(0,1,0),(0,0,1),(4,6,9)]:
            def value(v):
                return sum(a*b for a,b in zip(price,(v[0],v[1],78-v[2]),strict=True))
            self.assertLess(29*value([38,22,39])+value([0,164,0]),30*value([37,28,35]))

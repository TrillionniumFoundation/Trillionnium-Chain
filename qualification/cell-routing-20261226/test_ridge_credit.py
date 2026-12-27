from copy import deepcopy
from fractions import Fraction as F
import json
import os
from pathlib import Path
from random import Random
import unittest

from ridge_catalog import encode,load
from ridge_worlds import admitted,build,invert,predict,selected,solve,tally,verify,world
from ridge_credit import investigate,path_mean,weak_max

BASE = Path(__file__).resolve().parent


class Utility(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(os.environ["RIDGE_DATA"])
        cls.spec,*cls.inputs = load(cls.root)
        cls.data = build(cls.root)

    def test_all_worlds(self):
        data = self.data
        self.assertEqual(encode(data)+b"\n",(BASE/"ridge_worlds.json").read_bytes())
        self.assertEqual(encode(investigate(data))+b"\n",(BASE/"ridge_credit.json").read_bytes())
        for m,n,width,*values in data["rows"]:
            self.assertEqual(n,[0,42,43,64][m%4])
            self.assertEqual(width,61*(m>>2).bit_count()+int(bool(m&4)))
            self.assertEqual([r[6] for r in values],[90,2880,5120])
            if not m&3:
                self.assertEqual([r[2] for r in values],[0,0,0])

    def test_producer(self):
        plans = {k:world(m,*self.inputs)[1] for m,k in ((63,"script"),(62,"single"))}
        out = verify(self.spec,plans,self.inputs[-1])
        self.assertEqual(out["changed"],{"script":[[2545,15,14]],"single":[]})
        bad = deepcopy(plans)
        bad["single"]["original"][4] ^= 1
        with self.assertRaises(ValueError):
            verify(self.spec,bad,self.inputs[-1])
        wrong = deepcopy(self.spec)
        wrong["ridge_refine_script.json"]["results"]["script"]["events"][1][1] = 2
        with self.assertRaises(ValueError):
            verify(wrong,plans,self.inputs[-1])

    def test_boundaries(self):
        q = (1<<25)-1
        for n in range(q-2,q+3):
            self.assertEqual(selected(n,1<<26),n>=q-1)
        for n in range(-5,6):
            self.assertEqual(selected(n,10),n>=5)
        with self.assertRaises(ValueError):
            invert([[1,1],[1,1]],[0,0])
        with self.assertRaises(ValueError):
            tally([0],[0])
        with self.assertRaises(ValueError):
            world(True,*self.inputs)

    def test_predict(self):
        rng = Random(73)
        for n in [0,1,3,7,16]:
            x = [rng.randrange(16) for _ in range(n)]
            y = [rng.randrange(1,16) for _ in range(n)]
            d,t = solve(x,y)
            direct = []
            for q in range(32):
                s = [sum(F(((v&q).bit_count()+1)*r[k],d) for v,r in zip(x,t,strict=True))
                     for k in range(4)]
                direct.append(sum((round(v*2**24)>=2**23)<<i for i,v in enumerate(s)))
            self.assertEqual(predict(d,t,x,range(32)),direct)

    def test_exact_shares(self):
        self.assertEqual(path_mean([F(m==63) for m in range(64)]),[F(1,6)]*6)
        self.assertEqual(path_mean([F(bool(m&3)) for m in range(64)]),[F(1,2)]*2+[F()]*4)
        self.assertEqual(path_mean([F(m.bit_count()) for m in range(64)]),[F(1)]*6)
        r = investigate(self.data)
        for p in r["results"].values():
            self.assertEqual(sum(F(*z) for z in p["shapley"]),F(*p["full"]))
        self.assertEqual(len(r["stable_positive"]),9)
        self.assertNotIn(63,r["stable_positive"])
        self.assertFalse(r["payment"] or r["authority"])

    def test_weak_not_adjacent(self):
        a = [[0]*3 for _ in range(64)]
        a[1][1] = 1
        self.assertTrue(weak_max(a,1))
        self.assertFalse(weak_max(a,7))
        self.assertTrue(weak_max(a,6))
        self.assertEqual(sum(admitted(3,i) for i in range(64)),64)

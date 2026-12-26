from copy import deepcopy
from fractions import Fraction as F
from itertools import combinations
import os
from pathlib import Path
from random import Random
import unittest

from edit_game import PINS,read,validate,differences,robust,verify,loss_vector,worst,dot,equilibrium,simple


class EditGame(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(os.environ["PUBLIC_NATIVE"])
        cls.docs = [read(root,k) for k in PINS]
        cls.delta = differences(validate(*cls.docs))

    def test_failures_rejected(self):
        for k in range(6):
            docs = deepcopy(self.docs)
            if k==0:
                docs[0]["counts"][0][0][0] = True
            elif k==1:
                docs[0]["counts"].pop()
            elif k==2:
                docs[0]["counts"][0][0][2] = 0
            elif k==3:
                docs[0]["counts"][0][1][1] += 1
            elif k==4:
                docs[1]["panels"]["256_32"]["flips"][0] += 1
            else:
                docs[2]["probe"][1]["sha256"] = "00"*32
            with self.assertRaises(ValueError):
                validate(*docs)

    def test_saddle(self):
        for matrix,correct in (([[7]],7),([[3,0],[0,6]],2),
                              ([[0,0,0],[0,0,0]],0),([[-1,1],[1,-1]],0),
                              ([[4,-3,2],[4,-3,2],[4,-7,3]],-3)):
            p,v,d = equilibrium(matrix)
            self.assertEqual(v,correct)
            self.assertEqual(min(dot(p,col) for col in zip(*matrix)),v)
            self.assertEqual(max(dot(r,d) for r in matrix),v)

    def test_removal_oracle(self):
        rng = Random(527)
        for _ in range(9):
            data = [[[rng.randrange(-6,7) for _ in range(3)] for _ in range(3)]
                    for _ in range(6)]
            p = [F(2,7),F(1,7),F(4,7)]
            for axis in range(3):
                for k in range(7):
                    ref = min(dot(p,loss_vector(data,axis,t)) for n in range(k+1)
                              for t in combinations(range(6),n))
                    self.assertEqual(worst(data,p,k,axis)[0],ref)

    def test_all_cuts_as_control(self):
        data = [[[2,6,0],[1,0,3]],[[-1,4,3],[2,-3,-2]],[[4,-2,1],[0,3,2]]]
        for k in range(4):
            cuts = [loss_vector(data,j,t) for j in range(3) for n in range(k+1)
                    for t in combinations(range(3),n)]
            _,v,_ = equilibrium(list(zip(*cuts)))
            self.assertEqual(v,F(robust(data,k)["margin"]))

    def test_certificate(self):
        for k in range(5):
            a = robust(self.delta,k)
            p = list(map(F,a["mix"]))
            v = F(a["margin"])
            d = [(r["axis"],r["omitted"],F(r["weight"])) for r in a["dual"]]
            self.assertEqual(list(map(str,verify(self.delta,k,p,v,d))),a["upper"])
            self.assertEqual(v>0,k<4)
            for bad in ([(-1,(),F(1))],[(2,(0,0),F(1))],[(1,(128,),F(1))],[]):
                with self.assertRaises(ValueError):
                    verify(self.delta,k,p,v,bad)
            with self.assertRaises(ValueError):
                verify(self.delta,k,p,v+1,d)

    def test_literal_mixture(self):
        report = simple(self.delta)
        self.assertEqual([v["total"] for v in report["components"]],[129,562,2109])
        for j in range(3):
            for a,b in combinations(range(128),2):
                self.assertGreater(dot(report["weights"],loss_vector(self.delta,j,(a,b))),0)

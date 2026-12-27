"""The linear decision certificate and transfer game must also work where grand pooling fails."""
from fractions import Fraction as F
import json
import os
from pathlib import Path
import unittest

import numpy as np

from coalition_core import (COST,GROUPS,SIDES,bases,dot,exact,frontier,objections,shapley)
from coalition_fit import K,certificate,fraction_free,solution,table


class Game(unittest.TestCase):
    def test_extreme(self):
        d = {row[0] for row in bases()}
        self.assertEqual(len(d),42)
        self.assertTrue(all(sum(COST[s]*w for s,w in dual)<=12 for dual in d))
        self.assertEqual(len({x for x in d if sum(COST[s]*w for s,w in x)==12}),1)

    def test_pure_cost(self):
        info = frontier(COST)
        self.assertEqual(info["cap"],"1")
        self.assertEqual(shapley(COST),[F(3)]*4)
        self.assertFalse(objections(COST,[3]*4)["all"])

    def test_pair_cycle(self):
        v = {s:int(s in (3,5,6,15)) for s in GROUPS}
        info = exact(v)
        self.assertEqual(F(info["subsidy"]),F(1,2))
        self.assertIsNone(frontier(v)["cap"])
        self.assertTrue(objections(v,[F(1,3)]*3+[F(0)])["missed"])

    def test_negative(self):
        v = {s:1-s.bit_count() for s in GROUPS}
        self.assertEqual(exact(v)["subsidy"],"3")
        self.assertIsNone(frontier(v)["cap"])

    def test_primal_dual(self):
        rng = np.random.default_rng(907)
        for _ in range(12):
            v = {s:0 if s in SIDES else int(rng.integers(-90,100)) for s in GROUPS}
            proof = exact(v)
            x = list(map(F,proof["pay"]))
            self.assertTrue(all(dot(s,x)>=v[s] for s in GROUPS))
            self.assertEqual(sum(x),sum(v[s]*F(w) for s,w in proof["dual"]))
            self.assertTrue(all(sum(F(w) for s,w in proof["dual"] if s&p)==1 for p in SIDES))


class Decisions(unittest.TestCase):
    def test_solve(self):
        rng = np.random.default_rng(618)
        x = rng.integers(-22,23,(54,64),dtype=np.int64)
        x[:,-1] = 31
        y = rng.integers(1,59,42)
        best,stat = solution(x[:42],y,x)
        a = x[:42].T@x[:42]+3844*np.eye(64,dtype=np.int64)
        b = x[:42].T@np.eye(60,dtype=np.int64)[y]
        w,d = fraction_free(a,b)
        exact = x.astype(object)@w*10**10-d*np.arange(60,dtype=object)
        self.assertEqual(best.tolist(),np.argmax(exact,axis=1).tolist())
        bad,_ = certificate(a,b,x,np.rint(np.linalg.solve(a,b)*K).astype(np.int64),(best+1)%60)
        self.assertEqual(len(bad),len(x))

    def test_missing_columns(self):
        x = np.zeros((32,64),dtype=np.int64)
        x[:,0],x[:,-1] = 124,31
        z = x.copy()
        z[:,0] *= -1
        best,_ = solution(z,np.zeros(len(x),dtype=np.int64),x)
        self.assertEqual(set(best),{1})

    def test_shapes(self):
        x = np.full((32,64),31,dtype=np.int64)
        y = np.zeros(32,dtype=np.int64)
        for i in [0,63]:
            bad = x.copy()
            bad[7,i] = 125
            with self.assertRaises(ValueError):
                solution(bad,y,x)

    @unittest.skipUnless(os.getenv("MASSIVE_DATA"),"set MASSIVE_DATA to the pinned Hepta directory")
    def test_replay(self):
        for key in ("m","e"):
            doc = json.loads(Path(__file__).with_name("coalition_"+key+".json").read_bytes())
            actual = table(os.environ["MASSIVE_DATA"],key)
            self.assertEqual(doc,json.loads(json.dumps(actual)))


if __name__=="__main__":
    unittest.main()

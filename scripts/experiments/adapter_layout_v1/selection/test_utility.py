"""Replicate the discovery cases and independently check the moment identity."""
import itertools
import json
from math import isclose
import unittest
import numpy as np

from frontier import solve
from mean_guard import moments, parameters, test_path
from utility_replay import HERE, replay, summarize


def same(a,b):
    if type(a) is float:
        return type(b) is float and isclose(a,b,rel_tol=1.e-9,abs_tol=1.e-12)
    if isinstance(a,list):
        return isinstance(b,list) and len(a)==len(b) and all(same(i,j) for i,j in zip(a,b,strict=True))
    if isinstance(a,dict):
        return isinstance(b,dict) and a.keys()==b.keys() and all(same(a[k],b[k]) for k in a)
    return type(a) is type(b) and a==b


class Utility(unittest.TestCase):
    def test_full_replay(self):
        actual = json.loads(json.dumps(replay(),allow_nan=False))
        archived = json.loads((HERE/"replay.json").read_bytes())
        for x,y in zip(actual["rows"],archived["rows"],strict=True):
            self.assertTrue(same(x,y), (x["index"],x["condition"]))
        self.assertTrue(same(actual,archived))
        report = summarize(actual)
        self.assertEqual([r["win_adopts"] for r in report],[16,0,16])
        self.assertEqual([r["expected"] for r in report],[16,0,0])
        self.assertEqual([r["clipped_adopts"] for r in report],[16,0,13])
        self.assertEqual([r["mean_adopts"] for r in report],[16,0,0])

    def test_all_signs(self):
        t = np.array([[2.,1.],[1.,-3.]])/8
        m = np.array([[3.,-1.],[1.,-2.]])/8
        conf = parameters(t,m)
        for c in [-3,1]:
            gains = []
            for row in itertools.product([-1.,1.],repeat=4):
                x,e = np.array(row).reshape(2,2)
                y = c*x@t+e/16
                gains.append(.95*np.mean(y**2)-np.mean((y-x@m)**2))
            a,b = moments(t,m,c)
            self.assertAlmostEqual(a,np.mean(gains),places=12)
            self.assertAlmostEqual(b,np.mean(np.square(gains)),places=12)
            self.assertLessEqual(b,conf["intercept"]-conf["slope"]*a)
        self.assertLessEqual(conf["rate"]*conf["slope"],4)

    def test_nonpositive_gain(self):
        params = dict(rate=2.,intercept=.05)
        self.assertEqual(test_path([-2.]*128,params,8,640),(False,128,1.))
        with self.assertRaises(ValueError):
            test_path([float("nan")],params,8,640)

    def test_cost_intersections(self):
        rows = json.loads((HERE/"result.json").read_bytes())["runs"]
        spans = solve(rows)
        self.assertEqual([b for b,l,h in spans],[1,2,4,8,16,32,64,128])
        self.assertEqual(spans[0][1],0)
        self.assertIsNone(spans[-1][2])
        for a,b in zip(spans,spans[1:]):
            self.assertEqual(a[2],b[1])
        for h in (0,1,10,100,1000):
            best = [b for b,l,u in spans if l<=h and (u is None or h<=u)]
            self.assertEqual(best,[{0:1,1:16,10:32,100:64,1000:128}[h]])


if __name__ == "__main__":
    unittest.main()

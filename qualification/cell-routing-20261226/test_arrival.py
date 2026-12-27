"""Check the algebra on independent integer examples and enumerate finite continuations."""
from itertools import product
import json
import os
from pathlib import Path
import unittest
import numpy as np

from arrival_accounts import accounting,analyze,envelope,reachable
from arrival_exact import K,LAM,body,certify,observe,residual_bounds,solve

ROOT = Path(__file__).resolve().parent


class Promises(unittest.TestCase):
    def test_extremal(self):
        # For every binary budget table, exhaust all 128 candidate allocations.
        universe = [(0,*v) for v in product((0,1),repeat=7)]
        monotone = [v for v in universe if all(v[s]<=v[s|m] for s in range(8) for m in (1,2,4))]
        for budget in universe:
            valid = [v for v in monotone if all(x<=y for x,y in zip(v,budget,strict=True))]
            result,_ = envelope(budget,0)
            self.assertIn(tuple(result),valid)
            self.assertEqual(result,[max(z) for z in zip(*valid,strict=True)])

    def test_successors(self):
        for s in range(8):
            for j in range(4):
                observed = set()
                stack = [(s,j)]
                visited = set()
                while stack:
                    t,n = stack.pop()
                    if (t,n) in visited:
                        continue
                    observed.add(t)
                    visited.add((t,n))
                    for a in (1,2,4):
                        if not a&t:
                            stack.append((t|a,n))
                        elif n:
                            stack.append((t^a,n-1))
                self.assertEqual(sorted(observed),reachable(s,j))

    def test_overdraw(self):
        table = [0,16,-9,-2,-8,2,-2,8]
        d = accounting(table)
        self.assertEqual(d["peak"],18)
        self.assertEqual(d["final"],[18,14,9,9,8,8])
        self.assertEqual(d["guaranteed"][0][1],0)
        self.assertEqual(d["guaranteed"][1][7],0)
        self.assertEqual(d["paths"][0],["124",[[1,16,0,0,0],[3,16,16,0,0],[7,26,18,8,0]]])
        with self.assertRaises(ValueError):
            accounting([0.,1,2,3,4,5,6,7])

    def test_known_vectors(self):
        h = np.zeros((64,60),dtype=np.int64)
        h[0,0] = 3
        h[1,0] = 4
        h[0,1:] = -1
        h[1,1:] = -1
        x = np.zeros((0,64),dtype=np.int64)
        q = np.zeros((2,64),dtype=np.int64)
        q[:,0] = [12,-12]
        q[:,-1] = 31
        y,proof = solve(x,np.empty(0,dtype=int),h,q)
        self.assertEqual(y.tolist(),[0,1])
        self.assertGreater(proof["slack"],0)
        a = LAM*np.eye(64,dtype=np.int64)
        b = np.zeros_like(h)
        u = np.zeros_like(h)
        with self.assertRaises(ValueError):
            certify(a,b,h,u,q)
        h[0,0] = h[1,0] = 0
        with self.assertRaises(ValueError):
            residual_bounds(a,b,h,u)

    def test_observed(self):
        folder = Path(os.environ["MASSIVE_DATA"])
        self.assertEqual(body(observe(folder))+b"\n",(ROOT/"arrival_vt.json").read_bytes())
        result = analyze(ROOT/"arrival_vt.json",folder)
        self.assertEqual(body(result)+b"\n",(ROOT/"arrival_accounts.json").read_bytes())
        for panel in result.values():
            for policy in panel.values():
                for group in ("seen","new","all"):
                    for _,trace in policy[group]["paths"]:
                        for index,(_,credit,gap,held,one) in enumerate(trace):
                            self.assertEqual(gap,max(0,credit-policy[group]["cap"][trace[index][0]]))
                            self.assertLessEqual(one,held)


if __name__=="__main__":
    unittest.main()

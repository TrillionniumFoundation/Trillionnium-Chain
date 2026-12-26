from fractions import Fraction as F
from itertools import product
from pathlib import Path
import json
import os
import unittest
import deadline_bound as m

HERE = Path(__file__).resolve().parent


def policies(u,t,b,f):
    # A fair hidden sign. For each message choose STOP, SUBMIT 0 or SUBMIT 1.
    values = {}
    for msg,act in product((-1,0,1),repeat=2):
        total = 0
        for target in (0,1):
            if msg==-1:
                w = f*m.GRID
            else:
                w = (20-f)*(b if target==msg else m.GRID-b)
            r = -u if act==-1 else (m.U if act==target else -m.U)-u
            total += w*(r-5*max(0,-r-t))
        values[msg,act] = total
    best = max(sum(values[msg,act] for msg,act in zip((-1,0,1),actions))
               for actions in product((-1,0,1),repeat=3))
    return max(0,best-2*m.M*(m.utility(0,t)+48))


class Maximin(unittest.TestCase):
    def test_actions(self):
        for u,t,b,f in product((14,30,52,78,240),(-800,-163,0,10,95,780,900,1040),
                               (2048,*m.TABLE,4096),(0,2,5,20)):
            direct = policies(u,t,b,f)
            self.assertEqual(direct,2*max(0,m.deltas(u,t,b,f)))

    def test_envelope(self):
        costs = m.compress()
        for t in (-800,-301,0,41,802,1040):
            base = m.N*m.M*(4*m.utility(0,t)-t)//4
            direct = base+sum(n*max(0,m.deltas(u,t,b,f)) for u,n in costs.items()
                              for b in m.TABLE for f in (0,2,5))
            self.assertEqual(direct,m.envelope(costs,t))

    def test_artifact(self):
        data = json.loads((HERE/"deadline_bound.json").read_bytes())
        self.assertEqual(m.check(data["public_law"]),data)
        ans = data["minimax"]
        self.assertEqual(ans["argmax"],[0])
        self.assertGreater(F(ans["gain"]),F(ans["next_knot"]))
        self.assertLess(F(data["guard_gap"]),F(3,10**12))
        self.assertFalse(data["accepted_for_payment"])
        with self.assertRaises(ValueError):
            m.check(dict(data["public_law"],active=0))
        with self.assertRaises(ValueError):
            m.solve((0,0,0))

    def test_no_signal(self):
        self.assertEqual(m.solve((2048,)*3)["gain"],"0")

    @unittest.skipUnless(os.environ.get("DPACK"),"pinned public report unavailable")
    def test_cross_repo(self):
        self.assertEqual(m.verify_file(os.environ["DPACK"]),
                         json.loads((HERE/"deadline_bound.json").read_bytes()))

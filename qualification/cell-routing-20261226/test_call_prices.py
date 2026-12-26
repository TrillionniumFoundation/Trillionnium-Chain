from fractions import Fraction as F
from itertools import product
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from call_prices import data,dot,interval,observations,saddle,solve,validate,vectors


class CallPrices(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(os.environ["PUBLIC_CALLS"])
        cls.panel = observations(cls.root)

    def test_version(self):
        with TemporaryDirectory() as d:
            p = Path(d)/"quadratic_results.json"
            p.write_bytes((self.root/p.name).read_bytes()+b" ")
            with self.assertRaises(ValueError):
                data(Path(d),"quadratic_results")
        with self.assertRaises(ValueError):
            validate(dict(self.panel["bp"]["all"],miss=True),"all")

    def test_prices(self):
        d = self.panel
        for groups,w in [(("all",),F(65,94)),(("seen",),F(4,9)),(("unseen",),F(61,85)),
                         (("seen","unseen"),F(61,85))]:
            self.assertEqual(interval(d,"direct",["coefficients"],groups),(w,None))
        self.assertIsNone(interval(d,"direct",d,("all",)))
        self.assertEqual(interval(d,"wide",d,("seen","unseen")),(F(1446,19519),F(8223,2893)))

    def test_all_endpoints(self):
        d = self.panel
        for g in ("all","seen","unseen"):
            for x in [F(j,16) for j in range(129)]:
                costs = {k:r[g]["miss"]+x*r[g]["false_call"] for k,r in d.items()}
                for k in d:
                    v = interval(d,k,d,(g,))
                    self.assertEqual(v is not None and v[0]<=x and (v[1] is None or x<=v[1]),
                                     costs[k]==min(costs.values()))

    def test_duality(self):
        loss = vectors(self.panel,self.panel)
        r = saddle(loss)
        weights,prices = r["mixture"],{int(i):v for i,v in r["adversary"].items()}
        self.assertEqual(r["value"],F(10802584,73712321))
        for j in range(4):
            self.assertLessEqual(sum(loss[k][j]*p for k,p in weights.items()),r["value"])
        for l in loss.values():
            self.assertGreaterEqual(sum(l[j]*v for j,v in prices.items()),r["value"])

    def test_small_games(self):
        self.assertIsNone(solve([(1,1),(1,1)]))
        for a,b,c,d in product(map(F,range(3)),repeat=4):
            losses = {"x":(a,b),"y":(c,d)}
            r = saddle(losses)
            for i in range(11):
                p = (F(i,10),1-F(i,10))
                self.assertLessEqual(r["value"],max(dot(p,w) for w in zip(*losses.values())))
                self.assertGreaterEqual(r["value"],min(dot(p,w) for w in losses.values()))

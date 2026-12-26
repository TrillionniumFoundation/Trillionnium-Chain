from fractions import Fraction as Q
from itertools import product
import unittest

from workflow_price import dominates, regret, tally, window


class Price(unittest.TestCase):
    def test_accounting(self):
        v = dict(right=3,wrong=1,unneeded=2,missed=2,exact=5,calls=6)
        expert = dict(right=4,wrong=2,unneeded=4,missed=0,exact=4,calls=10)
        loss = regret(v,expert,10,6)
        self.assertEqual(loss,dict(uncorrectable=2,lost_correct=1,unnecessary=2,
                                   rejected_wrong=1,ceiling=8,exact=5))
        with self.assertRaisesRegex(ValueError,"fixed expert"):
            regret(dict(v,right=5),expert,10,6)
        m = dict(hits=5,binary_hits=6,miss=2,false_tool=2,right_tool=3,wrong_name=1,
                 tools="1/2",gate_tools="2/3",reply="1/2",full="1/2",binary="3/5")
        self.assertEqual(tally(m,10,6),v)
        with self.assertRaisesRegex(ValueError,"partition"):
            tally(dict(m,binary_hits=5),10,6)

    def test_all_small_windows(self):
        vectors = [dict(right=r,unneeded=f) for r,f in product(range(3),repeat=2)]
        for v,a,b in product(vectors,repeat=3):
            w = window(v,[a,b])
            for price in (Q(0),Q(1,4),Q(1,2),Q(1),Q(2),Q(3)):
                inside = w is not None and (price>w["lower"] or (not price and w["allow_zero"])) and (
                    w["upper"] is None or price<w["upper"])
                direct = all(v["right"]-r["right"]>price*(v["unneeded"]-r["unneeded"]) for r in (a,b))
                self.assertEqual(inside,direct)

    def test_strict_dominance(self):
        def v(r,f,w):
            return dict(right=r,unneeded=f,wrong=w,calls=r+f+w)
        a,b,c=v(4,1,0),v(8,5,2),v(5,6,2)
        cert=dominates(c,a,b,1,2)
        self.assertEqual(cert,dict(right=1,unneeded=-3,wrong=-1,calls=-3))
        self.assertIsNone(dominates(c,a,b,3,4))
        for f,w,u in product((0,1,100),repeat=3):
            def benefit(x):
                return x["right"]-f*x["unneeded"]-w*x["wrong"]-u*x["calls"]
            self.assertGreater(max(benefit(a),benefit(b)),benefit(c))

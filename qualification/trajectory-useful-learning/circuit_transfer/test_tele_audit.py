from fractions import Fraction as Q
import unittest

from tele_audit import RULES, SINGLE, adjudicate, bank, price


def example():
    y = dict(positions=20, episodes=4, verified=4, routed=8,
             multiplications_single=20, multiplications_once=38, multiplications_full=50)
    for k in RULES:
        y.update({k+"_full":"1/2", k+"_tools":"1/4", k+"_hits":10})
        for q in ("corrected","lost","changed"):
            y[k+"_"+q] = 0
    return y


class TeleAudit(unittest.TestCase):
    def test_reads(self):
        bank(example(), 4, 20, 4, 1, Q(5,2))
        for k, v in (("routed", 10), ("multiplications_full", 51), ("positions", 21),
                     ("multiplications_once", 37), ("verified", 3), ("routed", "17/2")):
            with self.assertRaises(ValueError):
                bank({**example(), k:v}, 4, 20, 4, 1, Q(5,2))

    def test_hits(self):
        for k, v in (("fixed_sum_hits",20), ("track_sum_hits","121/12"),
                     ("once_corrected", 1), ("track_vote_hits", 9), ("fixed_vote_tools","2")):
            with self.assertRaises(ValueError):
                bank({**example(),k:v}, 4, 20, 4, 1, Q(5,2))

    def test_equality_is_not_superiority(self):
        flags = {k:False for k in ("single_random","single_pool","vote_random","vote_pool",
                                   "vote_static","primary","secondary")}
        v = dict(n=20, episodes=4, outside=1, tools=10, selected=example(), random=example(),
                 flags=flags, controls={k:dict(full="1/2", tools=0, hits=10) for k in SINGLE})
        r = adjudicate(v, Q(5,2), 1)
        self.assertFalse(any(t["feasible"] for t in r["prices"].values()))
        v["flags"]["primary"] = True
        with self.assertRaisesRegex(ValueError, "flags"):
            adjudicate(v, Q(5,2), 1)

    def test_strict_boundary(self):
        self.assertEqual(price(Q(1,2), 6)["strict_upper"], Q(1,12))
        self.assertIsNone(price(-1, 4)["strict_upper"])
        self.assertIsNone(price(0, 7)["strict_upper"])
        with self.assertRaises(ValueError):
            price(1, 0)

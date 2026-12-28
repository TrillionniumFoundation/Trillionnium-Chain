"""Audit charge placement, interpolation, channel witnesses and funding caps."""
from copy import deepcopy
from fractions import Fraction as F
import json
from pathlib import Path
from unittest import TestCase

from available_check import ROOT,original
from information_check import table
from query_price import charged
from query_price_check import A,C,SCHEDULE,audit,cap_intervals,high,max_fee,peak,reconstruct,tabulate
from signal_check import search

HERE=Path(__file__).resolve().parent


class QueryCost(TestCase):
    @classmethod
    def setUpClass(cls):
        prior=json.loads((ROOT/"available_offer.json").read_bytes())
        data=original()
        cls.legal=[table(data,prior,e) for e in (0,1)]
        cls.catalog=[reconstruct(x) for x in cls.legal]
        cls.report=[json.loads((HERE/f"query_price_{e}.json").read_bytes()) for e in (0,1)]

    def test_exact_replay(self):
        for e in (0,1):
            r=audit(self.legal[e],self.report[e],e)
            self.assertEqual(r["hard_cap"]["maximum"],[3,22][e])
            self.assertEqual(r["tight"],[[2,"1/10"],[4,"1/10"]])

    def test_one_query_per_ambiguous_outcome(self):
        scores=[4,4,7,7,7,9,10]
        amounts=[(2,2),(2,2),(7,0),(5,2),(7,0),(5,4),(0,10)]
        self.assertEqual(charged(scores,amounts),(0,0,1,1,1,0,0))

    def test_hard_boundary_real_fees(self):
        for e,t in enumerate(self.catalog):
            b=max_fee(t,30)["maximum"]
            self.assertEqual(peak(t,F(b)-F(1,100)),30)
            self.assertEqual(peak(t,F(b)+F(1,100)),F(3001,100))
            with self.assertRaises(ValueError):
                max_fee(t,29)

    def test_piecewise_minimax_peak(self):
        for t in self.catalog:
            pieces=cap_intervals(t)
            for x in [F(j,3) for j in range(136)]+[F(1000)]:
                p=[r for r in pieces if r["start"]<=x][-1]
                self.assertEqual(peak(t,x),p["intercept"]+x*p["slope"])

    def test_fee_cannot_be_hidden(self):
        proof=self.report[0]["cases"][SCHEDULE.index(16)]["optimum"]
        with self.assertRaises(ValueError):
            search(tabulate(self.catalog[0],0),proof)

    def test_corrupt_dual(self):
        a=deepcopy(self.report[1]["cases"][0]["optimum"])
        a["cuts"][0][3][0][2]="0"
        with self.assertRaises(ValueError):
            search(tabulate(self.catalog[1],None),a)

    def test_reject_higher_peak_or_more_symbols(self):
        for key in ("cap","alphabet","fee"):
            a=deepcopy(self.report[0])
            if key=="cap":
                a["cases"][0]["minimum_peak"]+=1
            elif key=="alphabet":
                a["symbols"]=5
            else:
                a["cases"][0]["fee"]=0
            with self.assertRaises(ValueError):
                audit(self.legal[0],a,0)

    def test_high_fee_requires_the_two_panel_obstruction(self):
        proof=self.report[0]["cases"][SCHEDULE.index(16)]["optimum"]
        for g,i in ((A,4),(C,2)):
            t=deepcopy(self.catalog[0])
            z=list(t[8][g])
            z[i]=(0,0)
            t[8][g]=tuple(z)
            with self.assertRaises(ValueError):
                high(t,proof)

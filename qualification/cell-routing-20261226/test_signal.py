"""Recover all finite-game inequalities and reject changed witnesses."""
from copy import deepcopy
from fractions import Fraction as F
import json
from pathlib import Path
from unittest import TestCase

from available_check import ROOT,original
from information_check import table
from noisy_signal import game
from signal_check import audit,entry,EPS,frontier,lower,search,supports,upper

HERE=Path(__file__).resolve().parent


class Signals(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rates,cls.budget,cls.caps=[json.loads((HERE/f).read_text()) for f in
            ("noisy_signal.json","signal_budget.json","signal_caps.json")]
        cls.legal=table(original(),json.loads((ROOT/"available_offer.json").read_bytes()),0)
        cls.full=supports(cls.legal,None)
        cls.winner=cls.budget["cases"][0]["search"]

    def test_solve_small(self):
        value,x,y=game([[0,2],[3,0],[4,4]])
        self.assertEqual((value,x,y),(F(6,5),[F(3,5),F(2,5),0],[F(2,5),F(3,5)]))
        self.assertEqual(game([[0],[0]])[0],0)

    def test_verify(self):
        self.assertEqual(audit(self.rates,self.budget,self.caps),
                         dict(noise_states=384,classifier_cuts=378,constant_ranges=22,
                              checked_deviations=23247))

    def test_wrong_error(self):
        r=self.winner["records"][15]
        with self.assertRaises(ValueError):
            entry(self.full[15],25,F(1,2),r)

    def test_missing_label(self):
        r=deepcopy(self.winner)
        r["cuts"].pop(2)
        with self.assertRaises(ValueError):
            search(self.full,r)

    def test_malformed_mass(self):
        t=self.full[15]
        r=self.winner["records"][15]
        for invalid in ("0","-1","7/7","1/0x","1/0",""):
            x=deepcopy(r["plan"])
            x[0][0][1]=invalid
            with self.assertRaises(ValueError):
                upper(t,25,EPS,x)
        x=deepcopy(r["plan"])
        x[1].append(x[1][0])
        with self.assertRaises(ValueError):
            upper(t,25,EPS,x)

    def test_illegal_graph(self):
        x=deepcopy(self.winner["records"][15]["plan"])
        with self.assertRaises(ValueError):
            upper(self.full[0],25,EPS,x)
        with self.assertRaises(ValueError):
            upper(supports(self.legal,55)[15],25,EPS,x)

    def test_bad_dual(self):
        for slot,z in [(0,7),(1,"1/9"),(2,"-4")]:
            x=deepcopy(self.winner["records"][15]["dual"])
            x[0][slot]=z
            with self.assertRaises(ValueError):
                lower(self.full[15],25,EPS,x)

    def test_false_optimum(self):
        for v in ["0","31"]:
            r=deepcopy(self.winner["records"][15])
            r["value"]=v
            with self.assertRaises(ValueError):
                entry(self.full[15],25,EPS,r)

    def test_discontinuous_cap(self):
        levels=deepcopy(self.budget["cases"][0]["levels"])
        levels[1]["low"]+=1
        with self.assertRaises(ValueError):
            frontier(self.legal,25,levels)

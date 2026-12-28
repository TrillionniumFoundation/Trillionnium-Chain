"""Recount accepted tables and reject altered payment and information claims."""
from copy import deepcopy
import json
from pathlib import Path
from unittest import TestCase

from available_check import ROOT,original
from information_check import table
from post_audit import width
from post_check import audit,check_map,decode,indistinguishable,restricted
from post_fixed_check import restrict,verify_fixed
from signal_check import search

HERE=Path(__file__).resolve().parent


class PostEvidence(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prior=json.loads((ROOT/"available_offer.json").read_bytes())
        cls.data=original()
        cls.legal=table(cls.data,cls.prior,0)
        cls.adaptive=json.loads((HERE/"post_audit.json").read_bytes())
        cls.record=cls.adaptive["costs"][0]
        cls.fixed=json.loads((HERE/"post_fixed_0.json").read_bytes())

    def test_all_prices(self):
        report=audit(self.adaptive)
        self.assertEqual([r["full_information"] for r in report["results"]],[False,False,True]*2)

    def test_no_symbol(self):
        self.assertFalse(all(restricted(self.legal,1)))
        self.assertTrue(all(restricted(self.legal,2)))

    def test_same_sum_different_payouts(self):
        self.assertEqual(width([4,4,4],[(2,2),(2,2),(1,3)]),2)
        self.assertEqual(width([4,4,5],[(2,2),(2,2),(1,4)]),1)

    def test_missing_graph_or_unequal_score(self):
        for drop in (False,True):
            r=deepcopy(self.record)
            if drop:
                r["no_total"][0][1].pop()
            else:
                r["no_total"][0][1][0][1]=[1,1]
            with self.assertRaises(ValueError):
                indistinguishable(self.legal,r)

    def test_outside_decoder(self):
        rows=[[2,[[0,2,0,0],[1,1,0,0]]]]
        self.assertEqual(decode(rows,2,1),[1,1,0,0])
        for score,symbol in ((0,0),(2,-1),(2,2),(True,1),(2,True)):
            with self.assertRaises(ValueError):
                decode(rows,score,symbol)

    def test_changed_payment_or_graph(self):
        first=self.record["cases"][0]
        plan=first["optimum"]["records"][15]["plan"]
        for destroy in (0,1,2):
            decoder=deepcopy(first["decoders"][15])
            if destroy==0:
                decoder.pop()
            elif destroy==1:
                decoder[0][1][0][1][0][0]+=1
            else:
                decoder.append(decoder[0])
            with self.assertRaises(ValueError):
                check_map(self.legal,15,plan,decoder,2)

    def test_claim_larger_alphabet(self):
        good=self.record["cases"][2]["optimum"]
        with self.assertRaises(ValueError):
            search(restricted(self.legal,3),good)

    def test_unusable_fixed_bit(self):
        self.assertFalse(all(restrict(self.legal,0)))
        self.assertTrue(all(restrict(self.legal,self.fixed["game"]["post"])))

    def test_missing_post_or_pre_case(self):
        for stage in ("pre","post"):
            report=deepcopy(self.fixed)
            cuts=report["game"]["cuts"]
            if stage=="pre":
                cuts[0][1].pop()
            else:
                cuts.pop()
            with self.assertRaises(ValueError):
                verify_fixed(report,0,self.data,self.prior)

    def test_wrong_price(self):
        report=deepcopy(self.fixed)
        report["game"]["value"]="0"
        with self.assertRaises(ValueError):
            verify_fixed(report,0,self.data,self.prior)

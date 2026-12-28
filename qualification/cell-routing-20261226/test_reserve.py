"""Reject stale, unnormalized and insufficient reserve certificates."""
from copy import deepcopy
from fractions import Fraction as F
import json
from pathlib import Path
from unittest import TestCase

from reserve_check import ROOT, audit, continuous, forced, inspect, original, probabilities, reconstruct, table

HERE = Path(__file__).resolve().parent


class ReserveTest(TestCase):
    @classmethod
    def setUpClass(cls):
        prior = json.loads((ROOT/"available_offer.json").read_bytes())
        raw = original()
        cls.legal = [table(raw,prior,e) for e in (0,1)]
        cls.books = [json.loads((HERE/f"reserve_threshold_{e}.json").read_bytes()) for e in (0,1)]
        cls.previous = [json.loads((ROOT/f"query_price_{e}.json").read_bytes()) for e in (0,1)]
        cls.catalog = [reconstruct(legal) for legal in cls.legal]
        cls.certified = [audit(cls.legal[e],cls.books[e],e,cls.previous[e]) for e in (0,1)]

    def test_unchanged_optimum_and_tighter_witness(self):
        for e,result in enumerate(self.certified):
            self.assertEqual(result["strict_cuts"],9*63)
            self.assertEqual(result["upper_count"],9*16)
            self.assertEqual(result["rows"][6]["threshold"],(52,48)[e])
            self.assertEqual(result["rows"][-1]["previous_witness"],156)
            self.assertEqual(result["rows"][-1]["threshold"],(148,144)[e])
            self.assertEqual(result["rows"][3]["at_minimum"],("301/10","30")[e])

    def altered(self, edit):
        for e in (0,1):
            row = deepcopy(self.books[e]["cases"][6])
            edit(row)
            source = self.certified[e]["rows"][6]
            info = dict(expected=source["optimum"],minimum_peak=source["minimum"],
                        expected_plan_peak=source["previous_witness"])
            with self.assertRaises(ValueError):
                inspect(self.catalog[e],row,info)

    def test_threshold_cut_short(self):
        self.altered(lambda row: row.update(threshold=row["threshold"]-1))

    def test_previous_expensive_witness_is_not_minimal(self):
        self.altered(lambda row: row.update(threshold=60))

    def test_missing_partition(self):
        self.altered(lambda row: row["strict"].pop())

    def test_invalid_dual_mass(self):
        self.altered(lambda row: row["strict"][0][3][0].__setitem__(2,"0"))

    def test_unpriced_state(self):
        self.altered(lambda row: row["plans"].pop())

    def test_missing_reserve(self):
        self.altered(lambda row: row.update(minimum=37))

    def test_invalid_policy_mass(self):
        self.altered(lambda row: row["plans"][8][0][0].__setitem__(1,"1/2"))

    def test_unbudgeted_classifier(self):
        self.altered(lambda row: row.update(mask=0))

    def test_high_fee_condition(self):
        for e,tables in enumerate(self.catalog):
            summary = continuous(tables,self.books[e]["cases"][6],e)
            self.assertEqual(summary["strict"]["surcharge"],2)
            self.assertEqual(summary["minimum"]["surcharge"],6)
            self.assertEqual(summary["inequalities"],(14,28)[e])
            self.assertEqual(forced(tables,8,6)["panel"],0)

    def test_closed_form_on_fractional_prices(self):
        for d in (4,8):
            for fee in (F(32), F(3201,100), F(1000001,3)):
                distributions,_ = probabilities(1,d,fee)
                for row in distributions:
                    self.assertEqual(sum(p for _,p in row),1)
                    self.assertGreater(min(p for _,p in row),0)

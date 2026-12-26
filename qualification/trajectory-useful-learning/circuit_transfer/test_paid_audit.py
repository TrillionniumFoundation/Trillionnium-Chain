from fractions import Fraction as Q
from itertools import combinations
import json
from pathlib import Path
import unittest

from paid_audit import receipt
from paid_sampling import cdf,design,frontier,null_count


class TestPaidAudit(unittest.TestCase):
    def test_design(self):
        for n in range(1,11):
            for k in range(n+1):
                draws=list(combinations(range(n),k))
                m=null_count(n,k)
                self.assertTrue(5*(m-1)<n-k<=5*m)
                x=frontier(n,k,Q(1,4))
                for lost in range(n+1):
                    failures=sum(sum(p<lost for p in draw)<=x for draw in draws)
                    self.assertEqual(cdf(n,lost,k,x),Q(failures,len(draws)))
                    if lost>=m:
                        self.assertLessEqual(4*failures,len(draws))
                for hits in range(k+1):
                    self.assertLessEqual(n-k-5*(hits+n-k),0)

    def test_caps(self):
        self.assertEqual(design(80,0,100)["first_even_if_clean"],24)
        self.assertIsNone(design(80,0,1600)["first_even_if_clean"])
        for args in ((-1,0,0,0),(10,12,4,1),(10,1,12,1),(5,5,2,False)):
            with self.assertRaises(ValueError):
                cdf(*args)

    def test_ledger(self):
        v=dict(n=6,mandatory=2,opportunities=4,chosen=1,probes=1,feedback=2,learned=2,
               calls=10,reference=12,improvable=3,hits=1,probe_hits=1,served_hits=2,
               delivered=2,ok=5,fifths=15)
        receipt(v,"serve",6)
        for k in ("ok","calls","probes","probe_hits","delivered","learned","served_hits","reference","n","fifths"):
            with self.assertRaises(ValueError):
                receipt({**v,k:v[k]+1},"serve",6)
        with self.assertRaises(ValueError):
            receipt(v,"hide",6)

    def test_summary(self):
        r=json.loads(Path(__file__).with_name("paid_check.json").read_bytes())
        self.assertEqual(len(r["panels"]),16)
        self.assertEqual(sum(v["eligible_shards"] for v in r["panels"].values()),1)
        self.assertFalse(any(v["prices"]["feasible"] for v in r["panels"].values()))
        x=r["validation"]
        self.assertEqual(x["serve"]["before_checking"],"-853/5")
        self.assertEqual(x["cut"]["trials"][0]["best_positive"]["draws"],75)
        self.assertEqual(x["bucket"]["optimistic_costless_minimum"],65)

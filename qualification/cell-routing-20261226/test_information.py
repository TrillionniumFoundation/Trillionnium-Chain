from copy import deepcopy
import json
from pathlib import Path
from unittest import TestCase

from information_check import canonical,check,lower,table,verify_row
from available_check import ROOT,original
from information_offer import partitions

HERE=Path(__file__).resolve().parent


class Information(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc=json.loads((HERE/"information_offer.json").read_bytes())
        prior=json.loads((ROOT/"available_offer.json").read_bytes())
        cls.legal=table(original(),prior,0)
        cls.fixed,cls.adap=lower(cls.legal,True)

    def entry(self,r):
        j=r["messages"]-1
        return verify_row(r,self.legal,j+1,True,self.fixed[j],[a[j] for a in self.adap])

    def test_prior_and_frontiers(self):
        self.assertEqual(check(self.doc),dict(states=5824,prior_deviations=23247))
        for i,t in enumerate(self.doc["frontiers"]):
            self.assertEqual([r["static"] for r in t],[[30,15,9,5,4,2,0],[30,14,8,4,4,2,0]][i])
            self.assertEqual([r["adaptive"] for r in t],
                             [[30,15,9,4,4,2,0],[30,14,8,4,4,2,0]][i])

    def test_partition_count(self):
        p=list(partitions(7))
        self.assertEqual(len(p),877)
        self.assertEqual(len(set(p)),877)
        for groups in p:
            canonical(list(groups),len(groups))

    def test_no_overlap_or_missing(self):
        for item in ([1,3,124],[1,2,8],[126,1],[0,127],[True,126]):
            with self.assertRaises(ValueError):
                canonical(item,len(item))

    def test_budget_both_directions(self):
        for x in (14,16,True,15.):
            row=deepcopy(self.doc["total_only"][0][1])
            row["static"]=x
            with self.assertRaises(ValueError):
                self.entry(row)

    def test_unobservable_settlement(self):
        # Same gross reserve for two messages, but this witness cannot infer
        # every committed payout from its class and realized total.
        row=self.doc["frontiers"][0][1]
        self.assertEqual(row["static"],self.doc["total_only"][0][1]["static"])
        self.assertGreater(row["late_conflicts"],0)
        with self.assertRaises(ValueError):
            self.entry(row)

    def test_state_condition_and_availability(self):
        for i in range(3):
            row=deepcopy(self.doc["total_only"][0][3])
            if i==0:
                row["by_state"][0]=1
            elif i==1:
                row["graphs"][0][0]=[3,2,4,8]
            else:
                row["adaptive_groups"].pop()
            with self.assertRaises(ValueError):
                self.entry(row)

    def test_one_message(self):
        row=deepcopy(self.doc["total_only"][0][0])
        self.assertIsNone(row["static"])
        row["groups"]=[127]
        with self.assertRaises(ValueError):
            self.entry(row)

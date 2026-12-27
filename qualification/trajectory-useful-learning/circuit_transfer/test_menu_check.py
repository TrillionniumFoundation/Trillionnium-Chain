from fractions import Fraction as F
from pathlib import Path
import unittest
import json
import os
import numpy as np
import menu_check as m


class IndependentMenu(unittest.TestCase):
    def test_choice_ties(self):
        s = np.array([[0.,0.,1.],[2.,3.,8.],[4.,4.,0.]])
        owner = np.array([0,0,1])
        np.testing.assert_array_equal(m.choose(s,owner,np.array([0,1,0])),[0,2,0])
        self.assertEqual(m.probability(0,0),F(1))
        self.assertEqual(m.probability(0,5),F(1,16))

    def test_two_menus(self):
        arms = dict(m=np.zeros(m.TRAIN,dtype=int),s=np.full(m.TRAIN,2,dtype=int))
        cat = np.array([0,0,1,2])
        gold = np.full(m.TRAIN,1,dtype=int)
        val = m.query_cost(arms,gold,cat,set(),set(range(m.TRAIN)),"sm")
        self.assertEqual(val["options"],[0,m.TRAIN,0])
        arms["s"][:] = 1
        gold[:] = 3
        self.assertEqual(m.query_cost(arms,gold,cat,set(),set(),"ms")["checks"],0)

    def test_counts(self):
        r = json.loads(Path(__file__).with_name("menu_check.json").read_bytes())
        self.assertEqual(r["reconstructed"],58632)
        self.assertEqual(r["costs"]["ms"]["checks"],1061)
        self.assertEqual(r["costs"]["sm"]["checks"],1062)
        for k,p in r["panels"].items():
            self.assertEqual(sum(x*n for x,n in p["diffs"]),p["full"]-p["whole"])
            self.assertEqual(sum(v for _,v in p["diffs"]),p["ids"])
            self.assertEqual(p["full"]+p["lost_menu"],p["oracle_menu"])
            self.assertLessEqual(p["oracle_menu"],p["possible"])
        self.assertEqual(r["panels"]["new"]["oracle_menu"],498)
        self.assertFalse(r["production"] or r["settlement"])

    @unittest.skipUnless(os.environ.get("SEAL183"),"need public inputs and prediction file")
    def test_compare(self):
        o = m.report(*(Path(os.environ[k]) for k in ("MENU183","CALC_BASE","SEAL183")))
        self.assertEqual(m.encode(o)+b"\n",Path(__file__).with_name("menu_check.json").read_bytes())

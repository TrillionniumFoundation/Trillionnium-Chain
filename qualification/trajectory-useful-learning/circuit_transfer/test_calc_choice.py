from pathlib import Path
from fractions import Fraction as F
import os
import json
import unittest
import calc_choice as c


class ChoiceTest(unittest.TestCase):
    def test_tie(self):
        h = [([],0),([1],100),([2],99),([3],100)]
        self.assertEqual(c.contact("online",0,4,-1,h),[1])
        self.assertEqual(c.contact("online",0,4,1,h),[3])
        self.assertEqual(c.contact("online",0,4,-1,[([1],-1)]),[])
        self.assertEqual(c.contact("all",0,0,-1,[]),[])

    def test_relabel(self):
        v = json.loads(Path(__file__).with_name("calc_graph.json").read_bytes())["input"]
        z = c.proof(v)
        self.assertEqual(z["losing"],10)
        self.assertEqual([F(q) for q in z["means"]],[F(0),F(-13,3),F(-7),F(-3)])
        self.assertEqual(F(z["average"]),F(-11,6))
        v["cc_source"]["totals"][3][15] = z["original"]+1
        self.assertRaises(ValueError,c.proof,v)

    def test_counts(self):
        r = json.loads(Path(__file__).with_name("calc_choice.json").read_bytes())
        self.assertEqual(r["choices"],(1000+1491)*3*16)
        self.assertEqual(r["frames"],6*8*16*4)
        self.assertEqual(r["counts"]["online"]["all_safe"],0)
        self.assertFalse(r["production"] or r["settlement"])

    @unittest.skipUnless(os.getenv("PEER180"),"need replayed sealed actions")
    def test_offline(self):
        val = c.report(*(Path(os.environ[k]) for k in
            ("ARITHMETIC_ROOT","TRANSFER_INPUT","COG175","CALC_BASE","PEER180")))
        self.assertEqual(c.encode(val)+b"\n",Path(__file__).with_name("calc_choice.json").read_bytes())

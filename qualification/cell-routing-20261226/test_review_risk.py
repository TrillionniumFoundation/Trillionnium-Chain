from copy import deepcopy
from fractions import Fraction as F
import json
from pathlib import Path
import unittest

from review_risk import MODES, CAPS, risks, offer
from review_risk_check import ROOT, original, table, inspect, bounds, best, laws


class RiskTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = json.loads((Path(__file__).parent/"review_risk_0.json").read_bytes())
        data = original()
        cls.order = list(data)
        cls.legal = table(data,json.loads((ROOT/"available_offer.json").read_bytes()),0)

    def refused(self,fn):
        changed = deepcopy(self.source)
        fn(changed)
        with self.assertRaises(ValueError):
            inspect(changed,self.legal,0,self.order)

    def test_extremes(self):
        for model in MODES:
            for m in range(2,5):
                for n in range(1,10,2):
                    for t in range(n//2+1,n+1):
                        self.assertEqual(risks(n,t,m,model),bounds(n,t,m,model))
                for limit in CAPS:
                    self.assertEqual(offer(m,model,limit),best(m,model,limit))

    def test_common_shock(self):
        for n in (1,3,5,7,9):
            for model in MODES:
                self.assertTrue(all(sum(v)==1 and min(v)>=0 for v in laws(n,model)))
            for t in range(n//2+1,n+1):
                self.assertGreaterEqual(bounds(n,t,4,"marginal")[0],F(1,10))

    def test_two_vs_three(self):
        self.assertEqual(bounds(3,2,2,"product"),(F(7,250),0,F(7,250)))
        self.assertEqual(bounds(3,2,3,"product"),(F(7,250),F(27,1000),F(7,250)))
        self.assertEqual(bounds(5,4,4,"pair"),(F(1,60),F(1,10),F(1,10)))

    def test_wrong_model(self):
        self.refused(lambda z:z["cases"][1].update(model="product"))

    def test_unearned_assurance(self):
        self.refused(lambda z:z["cases"][7]["options"][-1].update(wrong="0"))

    def test_threshold(self):
        self.refused(lambda z:z["cases"][7]["options"][1].update(t=3))
        self.refused(lambda z:z["cases"][0]["options"][0].update(t=False))

    def test_escalation(self):
        self.refused(lambda z:z["cases"][6]["options"][3].update(escalate="0"))

    def test_ambiguity(self):
        self.refused(lambda z:z["losses"].pop())
        self.refused(lambda z:z["losses"][0][4].__setitem__(0,1))
        self.refused(lambda z:z["losses"][1].__setitem__(2,9999))

    def test_price(self):
        self.refused(lambda z:z["games"][2].update(scale=1))
        self.refused(lambda z:z["games"][4]["prices"].__setitem__(1,"4"))
        self.refused(lambda z:z["cases"][2].update(game=6))

    def test_proof(self):
        self.refused(lambda z:z["games"][0]["proof"]["cuts"].pop())
        self.refused(lambda z:z["games"][0]["proof"]["records"].pop())
        self.refused(lambda z:z["games"][0].update(target="0"))


if __name__=="__main__":
    unittest.main()

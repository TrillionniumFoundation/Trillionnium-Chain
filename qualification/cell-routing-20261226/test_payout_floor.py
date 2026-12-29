from copy import deepcopy
from fractions import Fraction as F
from itertools import product
import unittest

import payout_check as audit
import payout_floor as search


class PublicDispatch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = audit.bounds(0)
        cls.floor = audit.get("payout_floor.json")[0]
        cls.top = audit.get("payout_topup_0.json")

    def test_pair_minimum(self):
        for v in product(range(-2,3),repeat=4):
            for i,b in enumerate(audit.BITS):
                actual = min(audit.subtotal(v,s) for s in range(16) if s&b)
                self.assertEqual(actual,search.worst(v,(0,)*4,i))

    def test_lost_credit(self):
        t = deepcopy(self.top)
        t["pay"][15][0] = [0]*4
        with self.assertRaises(ValueError):
            audit.validate(self.a,t,F(3,5),True)

    def test_indistinguishable_panels(self):
        t = deepcopy(self.top)
        t["pay"][0][3][0] += 1
        with self.assertRaises(ValueError):
            audit.validate(self.a,t,F(3,5),True)

    def test_ineligible_seller(self):
        t = deepcopy(self.top)
        t["graphs"][0] = [3,2,4,8]
        with self.assertRaises(ValueError):
            audit.validate(self.a,t,F(3,5),True)

    def test_integer_type(self):
        t = deepcopy(self.top)
        t["pay"][0][0][0] = False
        with self.assertRaises(ValueError):
            audit.validate(self.a,t,F(3,5),True)

    def test_insufficient_reserve(self):
        t = deepcopy(self.top)
        t["reserve"] -= 1
        with self.assertRaises(ValueError):
            audit.validate(self.a,t,F(3,5),True)

    def test_incomplete_alignment(self):
        t = deepcopy(self.floor)
        t["order"][0],t["order"][1] = t["order"][1],t["order"][0]
        with self.assertRaises(ValueError):
            audit.check(0,t,self.top)

    def test_preserving_credits_alone_is_not_enough(self):
        x = dict(graphs=self.floor["unconstrained"],reserve=31)
        result = audit.validate(self.a,x,F())
        self.assertEqual(result["violations"],135)
        self.assertEqual(result["max_gain"],15)

    def test_cannot_disprove_witness(self):
        with self.assertRaises(ValueError):
            audit.disprove(self.a,32,F())

    def test_all(self):
        for e,v in enumerate(audit.main()):
            self.assertEqual([v[k]["peak"] for k in ("weak","full","extra")],
                             ([32,55,31],[36,48,30])[e])
            self.assertEqual(v["extra"]["net_signs"],([29,10,73],[31,19,62])[e])
            self.assertEqual(v["binding_net"][-1],(-11,-14)[e])
            for k in ("weak","full","extra"):
                self.assertEqual(v[k]["violations"],0)
                self.assertEqual(v[k]["withdrawal_tests"],2583)
                self.assertEqual(v[k]["promises"],448)
                self.assertEqual(v[k]["coalitions"],1680)


if __name__=="__main__":
    unittest.main()

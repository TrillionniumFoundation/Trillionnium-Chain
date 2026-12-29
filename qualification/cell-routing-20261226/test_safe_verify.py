from copy import deepcopy
from fractions import Fraction
import unittest

import safe_verify as v


class RobustDispatch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.receipts = v.get("safe_witnesses.json")
        cls.data = v.bounds(0)
        cls.expensive = v.bounds(1)

    def test_exact_frontier(self):
        full = v.main()
        self.assertEqual([t["ledger"]["peak"] for t in full],[37,40,44,44,59,37,56,41,62,62])
        self.assertEqual([t["ledger"]["net_sum"] for t in full],[606,520,376,376,0,336,58,264,0,0])
        self.assertEqual([t["no_trade_only"] for t in full],[4,6,6,6,16,6,15,6,16,16])
        for t in full:
            a = t["ledger"]
            self.assertEqual((a["withdrawal_tests"],a["coalitions"],a["promises"]),(2583,1680,448))
            self.assertEqual(a["violations"],0)
            self.assertLessEqual(a["max_gain"],0)
            self.assertEqual(a["net_signs"][0],0)

    def test_pins_are_necessary(self):
        groups = v.filter_graphs(self.data,0,"sum_nonnegative")
        r = v.propagate(groups,self.data[1],Fraction(3,5),37)
        self.assertEqual(sum(m[0][0] for m in r["survivors"]),621)
        above = list(v.better(r["survivors"],606))
        self.assertEqual(len(above),7)
        for pins in above:
            reject = v.propagate(groups,self.data[1],Fraction(3,5),37,pins)
            self.assertEqual((reject["empty"],reject["minimum"][-1]),(15,38))
        good = {i:tuple(g) for i,g in enumerate(self.receipts[0]["graphs"])}
        self.assertIsNone(v.propagate(groups,self.data[1],Fraction(3,5),37,good)["empty"])

    def test_graphs_with_subsidized_losses(self):
        for e,data in enumerate((self.data,self.expensive)):
            self.assertIn((11,3,4,8),data[0][15])
            self.assertNotIn((11,3,4,8),v.filter_graphs(data,e,"sum_nonnegative")[15])

    def test_strict_buyer_rejects_cross_subsidy(self):
        loose = v.filter_graphs(self.expensive,1,"sum_positive")
        hard = v.filter_graphs(self.expensive,1,"buyer_positive")
        self.assertIn((3,10,4,13),loose[15])
        self.assertTrue(all(set(row)=={v.BITS} for row in hard))

    def test_unsafe_assignment_fails(self):
        # Same exact credits and constraints, wrong safety filter.
        x = deepcopy(self.receipts[5])
        x["rule"] = "buyer_positive"
        with self.assertRaises(ValueError):
            v.certify(self.expensive,1,"buyer_positive",x)

    def test_relabelled_game(self):
        x = deepcopy(self.receipts[1])
        x["cost"] = False
        with self.assertRaises(ValueError):
            v.certify(self.data,0,x["rule"],x)

    def test_tampered_credits(self):
        x = deepcopy(self.receipts[1])
        x["pay"][0][1][0] += 1
        with self.assertRaises(ValueError):
            v.certify(self.data,0,x["rule"],x)

    def test_overstated_minimum(self):
        x = deepcopy(self.receipts[0])
        # Raising a single member by one in all states preserves incentives.
        # This remains feasible but does not achieve the minimum reserve.
        for state in x["pay"]:
            for amounts in state:
                amounts[0] += 1
        x["reserve"] += 1
        self.assertEqual(v.validate(self.data,x,Fraction(3,5),True)["violations"],0)
        with self.assertRaises(ValueError):
            v.certify(self.data,0,x["rule"],x)


if __name__=="__main__":
    unittest.main()

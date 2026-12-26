import json
import os
from pathlib import Path
import unittest

from recovery import experiment, feasible, load, validate


class TestRecovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(os.environ["PUBLIC_CIRCUIT"])

    def test_report(self):
        r = experiment(self.root)
        self.assertEqual(r,json.loads(Path(__file__).with_name("recovery.json").read_text()))
        self.assertFalse(r["external_benefit_established"] or r["reward_eligible"])
        self.assertFalse(r["3"]["comparisons"]["feedback_pass"])
        self.assertNotIn("per_world_common_price_limit",r["3"]["feedback"])

    def test_missing_world(self):
        p = load(self.root,"circuit_scores/order2")
        m = load(self.root,"circuit_lock")["2"]
        old = load(self.root,"circuit_scores/summary")["2"]["scores"]
        with self.assertRaisesRegex(ValueError,"coverage"):
            validate(p[:-1],m,old,2)
        m[2]["asked"][3] -= 1
        with self.assertRaisesRegex(ValueError,"budget"):
            validate(p,m,old,2)

    def test_aggregate(self):
        p = load(self.root,"circuit_scores/order2")
        m = load(self.root,"circuit_lock")["2"]
        old = load(self.root,"circuit_scores/summary")["2"]["scores"]
        old["visited"][2][0][0] += 1
        with self.assertRaisesRegex(ValueError,"aggregate"):
            validate(p,m,old,2)

    def test_conservation(self):
        feasible([4,12,0,0],4,False)
        feasible([0,8,4,8],4,False)
        feasible([4,16,4,0],4,True)
        for row,forced in (([4,12,0,0],True),([4,16,4,0],False),
                           ([False,8,4,4],True),([0,4,0,0],False),
                           ([4,8,0,0],False),([5,15,0,0],False)):
            with self.assertRaises(ValueError):
                feasible(row,4,forced)


if __name__=="__main__":
    unittest.main()

from collections import Counter
import json
import os
from pathlib import Path
import unittest

from joint_trials import audit, joint, plans, run, validate


class Independent(unittest.TestCase):
    def test_higher_order(self):
        cuts = plans([1,2])
        v,_ = joint(Counter({2:2,4:1,16:1}),[1,2],cuts)
        self.assertEqual(v["conflict_sizes"],{"3":1})
        self.assertEqual(v["cover_curve"],[0,3,4])
        self.assertEqual(v["minimum_policies"],2)

    def test_constant(self):
        for mass,curve in [({2:4},[0]),({0:1},[0,1]),({0:2,2:2},[0,2])]:
            self.assertEqual(joint(Counter(mass),[],plans([]))[0]["cover_curve"],curve)

    def test_size(self):
        self.assertEqual(len(plans(list(range(1,16)))),677)
        for t in [[1,1],[2],[0],[1,4],list(range(1,17))]:
            with self.assertRaises(ValueError):
                plans(t)

    def test_bounds(self):
        s = dict(groups=1,items=[[2,4]],nodes={"1":[4,0,0]},divisor=4)
        validate(s,[],1)
        for key,value in [("nodes",{"1":[4,1,1]}),("items",[[4,4]]),
                          ("items",[[2,2],[2,2]]),("items",[[2,3]])]:
            with self.assertRaises(ValueError):
                validate(dict(s,**{key:value}),[],1)


@unittest.skipUnless("PUBLIC_WHOLE" in os.environ,"public panel")
class Panels(unittest.TestCase):
    root = Path(os.environ.get("PUBLIC_WHOLE","."))

    def test_golden(self):
        self.assertEqual(run(self.root),json.loads(Path(__file__).with_name("joint_trials.json").read_bytes()))

    def test_cannot_reselect(self):
        d = "airline"
        parse = lambda n: json.loads((self.root/n).read_bytes())
        policy = parse("split_device.json")["policy"][d]
        support = parse("support_airline.json")["test"]
        cases = parse("whole_test_airline.json")
        frozen = parse("whole_dev_airline.json")["choices"]
        cases["choices"]["selection"]["main"] = []
        with self.assertRaisesRegex(ValueError,"locked decisions"):
            audit(policy,cases,support,d,"test",frozen)

    def test_marginals(self):
        parse = lambda n: json.loads((self.root/n).read_bytes())
        policy = parse("split_device.json")["policy"]["airline"]
        support = parse("support_airline.json")["dev"]
        cases = parse("whole_dev_airline.json")
        support[0]["counts"]["tool"][1] += 1
        with self.assertRaisesRegex(ValueError,"margins"):
            audit(policy,cases,support,"airline","dev")


if __name__=="__main__":
    unittest.main()

import json
import unittest
from dataclasses import replace
from fractions import Fraction as Q
from pathlib import Path

from demo import example, main, nonadditive, oracle, reference, sorted_tail
from tail_gate import Gate, Plan, Slot, Pair


class TailTests(unittest.TestCase):
    def test_frozen_exhaustive_observation(self):
        actual = json.loads(json.dumps(main(),default=str))
        expected = json.loads(Path(__file__).with_name("observation.json").read_text())
        self.assertEqual(actual, expected)

    def test_nonadditive_reverses_decision(self):
        values = nonadditive()
        p = Plan((Slot("a",1,"",(Pair(2,0,0,0),)),Slot("b",1,"",(Pair(2,3,0,0),))),
                 Q(1,2), Q(1), Q(), Q(), Q())
        self.assertEqual(Gate(p).bound(()).upper,values['correct_net'])
        self.assertLess(values['correct_net'],0)
        self.assertGreater(values['incorrect_net'],0)

    def test_fractional_tail_with_tied_losses(self):
        # 2.5 units = one at 9 and another 1.5 of two tied units at 4.
        p = Plan((Slot("a",1,"",(Pair(9,0,0,0),)),
                  Slot("b",2,"",(Pair(4,0,0,0),)),
                  Slot("c",2,"",(Pair(0,0,0,0),))),
                 Q(1,2), Q(1), Q(), Q(), Q())
        self.assertEqual(sorted_tail([9,4,4,0,0],Q(1,2)),6)
        self.assertEqual(Gate(p).bound(()).upper,Q(17,5)+6)

    def test_signed_support_endpoint_and_zero_risk(self):
        p = replace(example(),slots=(
            Slot("x",3,"",(Pair(-4,-3,0,2),Pair(-1,1,2,1))),
            Slot("y",2,"",(Pair(-2,4,2,0),Pair(-4,-5,3,4))),
            Slot("z",1,"",(Pair(-2,-1,2,1),Pair(3,1,4,3)))))
        for alpha in (Q(1),Q(1,100),Q(2,3),Q(1,2)):
            for beta in (Q(0), Q(1), Q(2,5)):
                plan = replace(p,alpha=alpha,risk=beta)
                g = Gate(plan)
                for prefix,value in oracle(plan).items():
                    self.assertEqual(g.bound(prefix).upper,value)
                    self.assertGreaterEqual(g.bound(prefix,0).upper,value)

    def test_repair_weak_inequality_and_margin_equality(self):
        plan = example()
        trace = (2,1,1,2,1,1)
        g = Gate(plan)
        self.assertEqual(reference(plan,trace),plan.margin)
        self.assertEqual(g.bound(trace[:2]).upper,plan.margin)
        self.assertFalse(g.bound(trace[:2],1).exact)
        self.assertGreater(g.bound(trace[:2],1).upper,plan.margin)
        for cap in (0,1,512):
            it = iter(trace)
            result = g.run(lambda name: next(it),cap)
            self.assertFalse(result.passed)
        repaired = Plan((Slot("a",1,"same",(Pair(0,1,3,1),)),
                         Slot("b",1,"same",(Pair(1,0,3,1),))),
                        Q(1,2),Q(1),Q(1),Q(),Q())
        self.assertTrue(Gate(repaired).run(lambda name: 0).passed)
        split = replace(repaired,slots=(repaired.slots[0],replace(repaired.slots[1],old="other")))
        self.assertFalse(Gate(split).run(lambda name: self.fail("unnecessary read")).passed)

    def test_correlation_and_one_time_fee(self):
        # Matching pairs can never yield positive gain. Independent marginal choices could.
        s = Slot("x",7,"",(Pair(5,5,0,0),Pair(-1,-1,0,0)))
        p = replace(example(),slots=(s,replace(s,name="y")))
        self.assertEqual(Gate(p).bound(()).upper,-p.fee)
        self.assertFalse(Gate(p).run(lambda name: self.fail("unnecessary read")).passed)

    def test_validation(self):
        p = example()
        for field in (dict(alpha=Q()),dict(price=-Q(1)),dict(risk=0.5),
                      dict(slots=()),dict(slots=(p.slots[0],)*2)):
            with self.assertRaises(ValueError):
                replace(p,**field)
        for bad in (-1,False,1.0,3,None):
            with self.assertRaises(ValueError):
                Gate(p).bound((bad,))
        for bad in (-2,False,2.0):
            with self.assertRaises(ValueError):
                Gate(p).bound((),bad)
        with self.assertRaises(ValueError):
            Gate(p).run(lambda name: None)
        with self.assertRaises(ValueError):
            Pair(0,0,0,-1)
        with self.assertRaises(ValueError):
            replace(p.slots[0],mass=0)


if __name__ == "__main__":
    unittest.main()

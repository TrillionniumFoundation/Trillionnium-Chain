"""Regression and boundary tests for the public synthetic calculator."""
from fractions import Fraction
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from demo import EXAMPLES, PATH, run
from paired_gate import Gate, Plan


def evaluate_example(key):
    sequence = iter(EXAMPLES[key])
    return Gate(Plan.load(PATH)).evaluate(lambda _:next(sequence))


class Tests(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads(PATH.read_text())

    def build(self):
        with TemporaryDirectory() as work:
            p = Path(work)/"plan.json"
            p.write_text(json.dumps(self.plan))
            return Gate(Plan.load(p))

    def test_every_prefix_matches_independent_oracle(self):
        result = run()
        self.assertEqual(result, json.loads(PATH.with_name("observation.json").read_text()))
        self.assertEqual(result["complete_traces"],1296)
        self.assertEqual(result["prefixes_checked"],1937)

    def test_exact_strict_tie(self):
        d = evaluate_example("strict_tie")
        self.assertEqual((d.status,d.best_possible_final),("reject_net",Fraction(1,8)))

    def test_shortcut_savings_cannot_mask_legacy_regression(self):
        d = evaluate_example("legacy_failure")
        self.assertEqual((d.status,d.pairs),("reject_retention",5))
        self.assertGreater(d.earned_less_fixed,Fraction(1,8))
        self.assertIsNone(d.best_possible_final)

    def test_coupled_bound_requires_expensive_repair(self):
        d = evaluate_example("cost_and_retention")
        self.assertEqual((d.status,d.pairs,d.evaluation_calls),("reject_net",3,12))
        self.assertEqual((d.earned_less_fixed,d.best_possible_final),(Fraction(3,8),Fraction(-1,8)))

    def test_recoverable_loss_does_not_force_rejection(self):
        d = evaluate_example("accepted")
        self.assertEqual((d.status,d.pairs,d.best_possible_final),("pass",6,Fraction(7,8)))

    def test_distinct_groups_cannot_subsidize_one_another(self):
        # Group b improves while group a falls behind.
        seq = iter(("gain","shortcut","gain","restore","level","level"))
        d = self.build().evaluate(lambda _:next(seq))
        self.assertEqual(d.status,"reject_retention")

    def test_exact_thirds_and_all_new_tasks(self):
        self.plan.update(slots=[["q","",["saving"]]],call_price=[1,3],fixed_charge=[1,6],
                         strict_margin=[1,6])
        self.assertEqual(self.build().evaluate(lambda _:self.fail("unnecessary")).pairs,0)
        self.plan["strict_margin"]=[1,7]
        d = self.build().evaluate(lambda _:"saving")
        self.assertEqual((d.status,d.best_possible_final),("pass",Fraction(1,6)))

    def test_never_observe_discarded_suffix(self):
        def observe(key):
            self.assertEqual(key,"n1")
            return "loss"
        self.assertEqual(self.build().evaluate(observe).pairs,1)

    def test_missing_or_out_of_support_is_invalid(self):
        for value in (None,1,"shortcut","other"):
            with self.assertRaises(ValueError):
                self.build().evaluate(lambda _:value)

    def test_duplicate_task_is_invalid(self):
        self.plan["slots"].append(self.plan["slots"][0])
        with self.assertRaises(ValueError):
            self.build()

    def test_exact_nonnegative_contract(self):
        for bad in (0.5, [1,0], [True,2], [-1,2]):
            self.plan["call_price"]=bad
            with self.assertRaises(ValueError):
                self.build()


if __name__=="__main__":
    unittest.main()

"""Small synthetic accounting and stage-choice checks."""
from pathlib import Path
import itertools
import runpy
import unittest

api = runpy.run_path(str(Path(__file__).with_name("stage_budget.py")))


class TestBudget(unittest.TestCase):
    def test_disjoint(self):
        inputs = dict(submit=[[0,1,2,4,8,16,17,20,21,22,34,35,36,37,40]],
                      handlers=[[23,26,27,31,32,33]],
                      pages=[[[45,50,55,90],6,[1,2,5,9,10,18,19,23,25,26],4]])
        simple = api["ledger"](inputs)
        detail = api["ledger"](inputs, True)
        self.assertEqual(sum(simple.values()),90)
        self.assertEqual(sum(detail.values()),90)
        self.assertEqual(simple["submit_wait"],10)
        self.assertEqual(simple["submit_handler"],12)
        self.assertEqual(detail["submit_work"],3)
        self.assertEqual(detail["submit_admission"],4)
        self.assertEqual(detail["dispatch_other"],4)
        self.assertEqual(simple["import_wait"],5)
        self.assertEqual(simple["import_other"],17)

    def test_covering_sets(self):
        # Brute force includes unused and zero-gain groups.
        for weights in itertools.product(range(4), repeat=3):
            labels = "ABC"
            for target in range(sum(weights)+1):
                options = api["options"](dict(zip(labels,weights)),target)
                covers = []
                for selected in itertools.product(range(2),repeat=3):
                    if sum(x*s for x,s in zip(weights,selected)) >= target:
                        covers.append({k for k,s in zip(labels,selected) if s})
                self.assertEqual(min(map(len,covers)), options["minimum"])
                self.assertEqual(set.intersection(*covers),set(options["compulsory"]))
                self.assertEqual({frozenset(c) for c in covers if len(c)==options["minimum"]},
                                 {frozenset(x["stages"])for x in options["choices"]})


if __name__ == "__main__":
    unittest.main()

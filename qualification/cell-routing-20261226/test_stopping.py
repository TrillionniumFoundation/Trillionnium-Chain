import os
import json
from pathlib import Path
import unittest

from stopping import N,audit,count_cases,discrepancy,replay,source,verify


class TestStop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(os.environ["PUBLIC_STOP"])

    def test_committed(self):
        r = verify(self.root)
        self.assertEqual(r,json.loads(Path(__file__).with_name("stopping.json").read_text()))
        self.assertEqual(r["decisions_eligible_for_payment"],0)

    def test_finite_cases(self):
        for i in range(4):
            self.assertEqual(sum(discrepancy(j,[0,5,7],i) for j in range(N)),count_cases(i))

    def test_timing_and_decision(self):
        replay(90261226,[],0,[428,0,1])
        for row in ([428,0,0],[429,0,1],[427,0,1],[428,1,1],[428,False,1]):
            with self.assertRaises(ValueError):
                replay(90261226,[],0,row)

    def test_bound(self):
        x = source(self.root,"readout_result")
        y = source(self.root,"sequential_result")
        x["ledger"]["budget"] -= 1
        with self.assertRaisesRegex(ValueError,"minimal fixed"):
            audit(x,y)


if __name__=="__main__":
    unittest.main()

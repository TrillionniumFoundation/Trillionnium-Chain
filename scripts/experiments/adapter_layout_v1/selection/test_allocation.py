"""Independent checks of finite-grid search, including a tiny exhaustive tree."""
from copy import deepcopy
from fractions import Fraction
from itertools import product
import json
import unittest

import dp_checker as check
from selection_dp import Trial, compress, record

DATA = json.loads((check.HERE / "result.json").read_text())


class Allocation(unittest.TestCase):
    def test_all_policies(self):
        rows = check.analyze(DATA)
        self.assertEqual([r["batch"] for r in rows], list(check.GRID))
        self.assertEqual(rows[0]["randomized_fixed_rows"], 126)
        self.assertEqual(rows[3]["randomized_fixed_rows"], 128)
        self.assertEqual(rows[-1]["average_rows"], 256)

    def test_exact_repeat(self):
        self.assertEqual(record(Trial(batch=32)), DATA["runs"][5])

    def test_threshold_schema(self):
        base = DATA["runs"][3]
        for i, replacement in [(0,[0,0]), (1,[3,1]), (1,[0,10]), (-1,[0,1]), (1,[False,1])]:
            changed = deepcopy(base)
            changed["policies"][0][i] = replacement
            with self.assertRaises(ValueError):
                check.verify(changed)
        with self.assertRaises(ValueError):
            compress(["AC"])

    def test_weights_and_duality(self):
        base = DATA["runs"][5]
        for field,new in [("weights", [[1,3]]*3), ("weights", [[1,4]]*3),
                          ("expectations", [[0,1]]*4), ("multipliers", [[0,1]]*2),
                          ("multipliers", [[-1,1]]*2), ("slots", 1), ("fixed", [160,1,[0,1],[0,1]])]:
            with self.assertRaises(ValueError):
                check.verify({**base,field:new})

    def test_must_sample(self):
        with self.assertRaises(ValueError):
            Trial(2,1).evaluate(["R","AA","AAA"])
        with self.assertRaises(ValueError):
            Trial(2,1).evaluate(["C","CC","CCC"])

    def test_tiny_exhaustive_search(self):
        # Allow a different action after 01 than after 10 in the exhaustive check.
        trial = Trial(horizon=2,batch=1)
        for x,y in [(0,0),(1,8),(11,13),(30,23),(52,40)]:
            _, optimum = trial.best_response(x,y,1)
            values = []
            for first in product("RCA", repeat=2):
                for final in product("RA", repeat=4):
                    value = 0
                    for index,(i,j) in enumerate(product([0,1],repeat=2)):
                        draws = 2 if first[i]=="C" else 1
                        action = final[index] if draws==2 else first[i]
                        mass = (7 if i else 3)*(7 if j else 3)
                        value += draws*(25+mass)+x*25*(action=="A")+y*mass*(action=="R")
                    values.append(value)
            self.assertEqual(optimum,min(values))

    def test_fixed_size_randomization(self):
        n,s,w,a,b = check.fixed_size(1,True)
        self.assertEqual(a,Fraction(1,640))
        self.assertLessEqual(b,Fraction(1,20))
        self.assertTrue(0 < s < n and 0 < w < 1)
        self.assertLess(n,check.fixed_size(1,False)[0])


if __name__ == "__main__":
    unittest.main()

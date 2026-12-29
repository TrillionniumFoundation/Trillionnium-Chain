import copy
import unittest

import rewire as rw
from rewire_check import edges, validate


class Reconnect(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record=rw.run()

    def test_zero_and_reuse(self):
        g=(3,2,4,8)
        h=(1,2,6,8)
        self.assertEqual(rw.repair(g,g,5,5),(0,0))
        self.assertEqual(rw.repair(g,h,3,5),(3,1))
        self.assertEqual(rw.repair(g,rw.BITS,0,0),(1,0))
        self.assertEqual(edges(h,g),1)
        with self.assertRaises(ValueError):
            rw.repair(g,g,3,2)

    def test_strict_and_capacity(self):
        p=[{"1":0,"3":2},{"2":0},{"4":0},{"8":0}]
        self.assertIsNone(rw.surplus(p,(3,2,4,8),1))
        self.assertEqual(rw.surplus(p,(3,2,4,8),0),1)
        self.assertEqual(rw.surplus(p,rw.BITS,1),0)
        self.assertNotIn((3,2,6,8),rw.ORDER)
        self.assertNotIn((15,2,4,8),rw.ORDER)

    def test_budget(self):
        for row in self.record["results"]:
            self.assertEqual(row["peak"][0],[0]*5)
            self.assertEqual(row["repairs_to_match"],[0,1,1,1,1])
            self.assertEqual([r[-1] for r in row["peak"]],[0,2,3,4,4])

    def test_independent_and_ties(self):
        for review in validate(self.record):
            self.assertEqual(review["instances"],2800)
            self.assertGreater(review["initial_ties_by_f"],0)
            self.assertEqual(review["joint"],2583)

    def test_false_caps(self):
        for adjustment in (-1,1):
            bad=copy.deepcopy(self.record)
            bad["results"][0]["peak"][1][0]+=adjustment
            with self.assertRaises(ValueError):
                validate(bad)


if __name__=="__main__":
    unittest.main()

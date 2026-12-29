from copy import deepcopy
import unittest

from payout_check import get
from review_exposure import brief,join,solve,trees
from review_exposure_check import expand,FULL,verify
from exposure_common import profile


class ExposureTests(unittest.TestCase):
    def test_cap_snapshots(self):
        # A later label budget must not retroactively mutate an earlier one.
        _,plans = solve(1,"bit",0)
        self.assertFalse(plans[2])
        self.assertEqual(list(plans[3]),[0])
        for k,r in enumerate(plans,1):
            for v in r.values():
                self.assertLessEqual(len(v),k)

    def test_distinct_exposures(self):
        _,plans = solve(5,"exact",0)
        self.assertEqual(sorted(plans[4]),[29,53,92,116])
        self.assertEqual(brief(plans[6])[0],[0])
        self.assertTrue(all(mask.bit_count()==4 for mask in plans[4]))

    def test_union_of_contingencies(self):
        x = join({1:[1],6:[6]},{3:3,4:4})
        self.assertEqual(set(x),{3,5,6})
        self.assertEqual(expand(x),expand([1,6])&expand([3,4]))
        self.assertEqual(expand([0]),FULL)
        self.assertEqual(expand([]),0)

    def test_price_threshold(self):
        _,a = solve(7,"five",3)
        _,b = solve(7,"five",4)
        self.assertTrue(a[4])
        self.assertFalse(b[4])
        self.assertTrue(b[5])
        with self.assertRaises(ValueError):
            trees(1,7,"five",-1)

    def test_supply_before_dispatch(self):
        menu = get("review_exposure.json")["data"]["five"]
        self.assertEqual(profile(menu,0,5)["n"],5)
        self.assertEqual(profile(menu,2,5)["choices"],[119,126])
        self.assertIsNone(profile(menu,4,5)["n"])

    def test_reject_false_record(self):
        original = get("review_exposure.json")
        v = deepcopy(original)
        v["data"]["bit"][0][0][1][0][0] = []
        with self.assertRaises(ValueError):
            verify(v)


if __name__=="__main__":
    unittest.main()

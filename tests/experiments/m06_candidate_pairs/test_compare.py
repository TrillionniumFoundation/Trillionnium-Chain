import copy
import json
import unittest

from compare import HERE, ORDERS, AB, BA, aligned, check_builds, observation, ratios, report


class Pairs(unittest.TestCase):
    def setUp(self):
        self.builds = json.loads((HERE / "builds.json").read_bytes())

    def test_balance(self):
        self.assertEqual(ORDERS.count(AB), 4)
        self.assertEqual(ORDERS.count(BA), 4)
        self.assertEqual(sum(i for i, order in enumerate(ORDERS) if order == AB), 14)
        self.assertEqual(sum(i for i, order in enumerate(ORDERS) if order == BA), 14)
        check_builds(self.builds)

    def test_membership(self):
        for key in ("profile", "orders", "stdout"):
            obj = copy.deepcopy(self.builds)
            if key == "orders":
                obj[key][0].reverse()
            elif key == "profile":
                obj[key]["opt_level"] = "2"
            else:
                obj[key]["main"][-1] = obj[key]["v10b"][0]
            with self.assertRaises(ValueError):
                check_builds(obj)

    def test_ratio_by_order(self):
        sample = [2 if x == AB else 0.5 for x in ORDERS]
        z = ratios(sample)
        self.assertEqual([z["earlier"], z["later"], z["lower"]], [0.5, 2, 4])
        self.assertEqual(z["leave_one_out"], [0.5, 2])
        with self.assertRaises(ValueError):
            ratios(sample[:-1])

    def test_identity(self):
        good = self.builds["stdout"]["main"][0]
        with self.assertRaises(ValueError):
            observation("v10b-0", good)
        with self.assertRaises(ValueError):
            aligned([observation("main-0", good)] * 21)

    def test_fresh_files(self):
        repeat = report(True)
        self.assertEqual(repeat["paired_records"], 1344)
        self.assertFalse(repeat["production_activation"])
        self.assertEqual(repeat["cohorts"][256]["by_revision"]["main"]["pairs"], 96)

    def test_recompute(self):
        v = report()
        self.assertEqual(v["paired_warmups"], 16 * 12)
        self.assertEqual(v["paired_records"], 16 * 84)
        self.assertEqual(v["pilot_records"], 5 * 84)
        self.assertIsNone(v["confirmed_tps"])
        self.assertEqual(set(v["cohorts"]), {2, 64, 256})


if __name__ == "__main__":
    unittest.main()

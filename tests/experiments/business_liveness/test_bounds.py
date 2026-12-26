"""Boundary and evidence tests for the business service model."""
import copy
import json
import unittest
from bounds import (advance, credit, depth_bound, eligible_through, guaranteed,
                    high_only, need, observation)
from verify import HERE, check_one, compare, receipt


class Packing(unittest.TestCase):
    g = [(2, 398), (3, 597), (1, 199), (2, 398)]

    def test_no_skip_or_partial_group(self):
        self.assertEqual(advance(self.g, 1, (4, 596)), 1)
        self.assertEqual(advance(self.g, 1, (4, 597)), 2)
        self.assertEqual(advance(self.g, 1, (2, 4096)), 1)
        self.assertEqual(advance(self.g, 1, (4, 796)), 3)

    def test_two_service_floors(self):
        hi = (4, 4096)
        self.assertEqual(need(self.g, hi), 3)
        self.assertEqual(high_only(3, 2, 1), 6)
        self.assertEqual(guaranteed(self.g, (0, 0), hi, 2, 1), 6)
        self.assertEqual(guaranteed(self.g, (4, 398), hi, 2, 1), 4)
        self.assertEqual(guaranteed(self.g, (4, 398), hi, 2, 2), 3)

    def test_unsupported_guarantees(self):
        self.assertIsNone(guaranteed(self.g, (0, 0), (3, 596), 3, 3))
        self.assertIsNone(guaranteed(self.g, (4, 398), (4, 4096), 2, 0))
        self.assertEqual(guaranteed(self.g, (4, 797), (8, 4096), 2, 0), 3)
        self.assertIsNone(eligible_through(1, None, 300))

    def test_expiry_inclusive(self):
        self.assertTrue(eligible_through(20, 3, 23))
        self.assertFalse(eligible_through(20, 4, 23))

    def test_outside_finite_scope(self):
        for args in [((2, 5), (3, 4), 2, 1), ((0, 0), (2, 3), 1, 2),
                     ((0, 0), (3, 4), 13, 0), ((0, 0), (3, 4), 0, 0)]:
            with self.assertRaises(ValueError):
                guaranteed(self.g, *args)


class Confirmation(unittest.TestCase):
    def test_symbolic_credits(self):
        examples = [credit(d, 2, 4, 3, 8) for d in range(10)]
        self.assertEqual(examples, [0, 2, 4, 8, 10, 12, 16, 18, 20, 24])
        self.assertEqual(depth_bound(6, 6, 4, 2, 4, 3, 8), 9)
        self.assertEqual(depth_bound(6, 6, 4, 2, 4, 3, 6), 12)
        self.assertEqual(depth_bound(6, 6, 2, 4, 4, 1, 4), 6)

    def test_work_large_integers_and_consistency(self):
        self.assertEqual(depth_bound(6, 6, 2**150, 1, 1, 1, 1), 6*2**150)
        with self.assertRaises(ValueError):
            credit(3, 2, 4, 3, 13)

    def test_fifo_clock_and_bottleneck(self):
        self.assertEqual(observation(2, 1, 3, 5, 2, 1, 4, 2), 22)
        self.assertEqual(observation(3, 1, 3, 1, 1, 9, 4, 2), 27)
        with self.assertRaises(ValueError):
            observation(0, 1, 3, 1, 1, 9, 4, 2)


class Native(unittest.TestCase):
    def setUp(self):
        self.trials = json.loads((HERE/"observed.json").read_bytes())

    def test_unqualified_native_data(self):
        self.assertIsNone(receipt()["failure_bound"])
        self.assertEqual(compare(self.trials)["vary"]["last_first_confirmation"], 10)

    def test_same_owner_evidence(self):
        self.trials[-1]["rows"][1]["groups"] = 1
        with self.assertRaises(ValueError):
            compare(self.trials)

    def test_one_sided_confirmation(self):
        trial = copy.deepcopy(self.trials[0])
        trial["rows"][5]["obs"][0][-1] = 1
        with self.assertRaises(ValueError):
            check_one(trial)


if __name__ == "__main__":
    unittest.main()

import collections
import copy
import json
import unittest

from verify import HERE, ORDER, base, check, dump, schedule, verify_row


class TestReadCost(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reference = base()
        cls.entry = json.loads((HERE/"observations/trial-0.json").read_bytes())[2]
        cls.receipt = json.loads((HERE/"observations/receipts.json").read_bytes())["runs"][2]

    def test_balance(self):
        for clock, owner in {(c, o) for o, c, _ in ORDER}:
            for h in range(1, 81):
                orders = [[(r+k+h-1) % 4 for k in (0, 1, 3, 2)]
                          for o, c, r in ORDER if (c, o) == (clock, owner)]
                for col in zip(*orders):
                    self.assertEqual(list(sorted(col)), [0, 0, 1, 1, 2, 2, 3, 3])
                pairs = collections.Counter(t for row in orders for t in zip(row, row[1:]))
                self.assertEqual(pairs, {(i, j): 2 for i in range(4) for j in range(4) if i != j})

    def test_later_release(self):
        want = [13, 8]
        self.assertEqual(schedule(want, "heap"), ([2, 2, 21, 0], want))
        self.assertEqual(schedule(want, "fifo"), ([1, 2, 13, 0], [13, 13]))
        self.assertEqual(schedule(want, "poll"), ([7, 8, 70, 0], want))

    def test_trial_fields(self):
        ref = self.reference["pulse"]
        verify_row(self.entry, ref, ORDER[2], self.receipt)
        for key in (0, 2, 3, 4):
            x = copy.deepcopy(self.entry)
            x[key] = [None, 0, 5, "wrong", []][key]
            with self.assertRaises(ValueError):
                verify_row(x, ref, ORDER[2], self.receipt)

    def test_summary(self):
        self.assertEqual(dump(check(HERE/"observations")), (HERE/"summary.json").read_text())


if __name__ == "__main__":
    unittest.main()

"""Independent enumeration and constructive checks of the slot model."""
from itertools import combinations_with_replacement, product
from collections import Counter
import unittest

from replica_slots import assign, minimum_window, outages, schedules
from replica_slots_study import study


def brute(holders, rates, receiver, offline):
    answers = []
    for route in product(range(len(rates)), repeat=len(holders)):
        if all((1 << d) & mask & ~offline and rates[d] for mask, d in zip(holders, route)):
            use = Counter(route)
            answers.append(max([(len(holders) + receiver - 1) // receiver] +
                               [(v + rates[d] - 1) // rates[d] for d, v in use.items()]))
    return min(answers, default=None)


class CapacityTests(unittest.TestCase):
    def test_small_direct_assignment_oracle(self):
        count = 0
        for m in range(4):
            for jobs in combinations_with_replacement(range(8), m):
                for rates in ((0, 1, 2), (1, 1, 1), (2, 3, 1)):
                    for receiver in (1, 4):
                        values = {f: brute(jobs, rates, receiver, f) for f in range(8)}
                        for k in range(4):
                            result = minimum_window(jobs, rates, receiver, k)
                            vals = [v for f, v in values.items() if f.bit_count() <= k]
                            expected = None if None in vals else max(vals)
                            self.assertEqual(result.ticks, expected)
                            self.assertLessEqual(result.offline.bit_count(), k)
                            self.assertEqual(values[result.offline], expected)
                            count += 1
                        for f, optimum in values.items():
                            bound = m if optimum is None else optimum
                            a = assign(jobs, rates, receiver, bound, f)
                            if optimum is None:
                                self.assertIsNone(a)
                                continue
                            self.assertIsNotNone(a)
                            slots = schedules(a, rates, receiver, bound)
                            self.assertEqual(sorted(j for row in slots for j in row), list(range(m)))
                            for row in slots:
                                self.assertLessEqual(len(row), receiver)
                                for j in row:
                                    self.assertTrue(jobs[j] & ~f & (1 << a[j]))
                                for d, c in Counter(a[j] for j in row).items():
                                    self.assertLessEqual(c, rates[d])
                            if optimum:
                                self.assertIsNone(assign(jobs, rates, receiver, optimum - 1, f))
        self.assertEqual(count, 3960)

    def test_chain_of_reassignments(self):
        self.assertEqual(assign((3, 6, 12, 1), (1, 1, 1, 1), 4, 1, 0), (1, 2, 3, 0))

    def test_receiver_and_joint_subset(self):
        self.assertEqual(minimum_window((7,) * 9, (8, 8, 8), 2, 1).ticks, 5)
        r = minimum_window((3, 3, 5, 5, 6, 6), (1, 1, 1, 10), 10, 1)
        self.assertEqual((r.ticks, r.limiting_domains, r.demand), (3, 7, 6))

    def test_limits(self):
        for args in [((True,), (1,), 1, 0), ((4,), (1,), 1, 0), ((), (), 2, 0),
                     ((), (2,), 1, 2), ((), (2,), 0, 0), ((), (-1,), 1, 0),
                     ((1,) * 65537, (1,), 1, 0), ((), (1,) * 17, 1, 1)]:
            with self.assertRaises(ValueError):
                minimum_window(*args)
        with self.assertRaises(ValueError):
            schedules((0, 0), (1,), 2, 1)
        with self.assertRaises(ValueError):
            assign((1,), (1,), 1, 1, 2)
        self.assertEqual(set(outages(3, 2)), set(range(7)))

    def test_recorded_counts_and_conditional_outcomes(self):
        report = study()
        self.assertEqual(report["input_records"], 44)
        self.assertIsNone(report["wan_time_seconds"])
        results = {(x["layout"], x["rates"], x["losses"]): x["window"]["ticks"]
                   for x in report["results"]}
        self.assertEqual(len(results), 24)
        self.assertEqual(results["pair_by_member", (3, 3, 3, 3), 1], 86)
        self.assertEqual(results["pair_by_chunk", (3, 3, 3, 3), 1], 30)
        self.assertEqual(results["weighted_pair", (1, 2, 4, 5), 1], 39)
        self.assertIsNone(results["weighted_pair", (1, 2, 4, 5), 2])
        self.assertEqual(results["triple_by_chunk", (1, 2, 4, 5), 2], 90)


if __name__ == "__main__":
    unittest.main()

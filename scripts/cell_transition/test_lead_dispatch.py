"""Synthetic positive scheduling examples, independent of database code."""
import unittest

from lead_dispatch import LeadDispatch


class LeadTest(unittest.TestCase):
    def test_light_first(self):
        d = LeadDispatch(4, [20, 1, 2])
        d.begin([0, 1, 0, 2])
        self.assertEqual([d.offer(i) for i in range(4)], [1, 0, 2, 3])
        self.assertEqual(d.queued_bytes, (0, 0, 0, 0))
        self.assertFalse(d.done)
        for i, slot in enumerate([1, 0, 2, 3]):
            d.complete(i, slot)
        self.assertTrue(d.done)

    def test_remaining_load(self):
        d = LeadDispatch(2, [2, 8, 4])
        d.begin([0, 1, 2, 2, 2])
        self.assertEqual(d.queued_bytes, (10, 12))
        self.assertEqual([d.offer(i) for i in range(2)], [0, 1])
        self.assertEqual(d.queued_bytes, (8, 4))
        d.complete(1, 1)
        self.assertEqual(d.offer(1), 4)
        d.complete(1, 4)
        self.assertEqual(d.offer(1), 2)
        self.assertEqual(d.queued_bytes, (4, 0))
        d.complete(0, 0)
        self.assertEqual(d.offer(0), 3)
        d.complete(0, 3)
        self.assertIsNone(d.offer(0))
        d.complete(1, 2)
        self.assertTrue(d.done)

    def test_lane_tie(self):
        d = LeadDispatch(2, [3])
        d.begin([0]*4)
        self.assertEqual([d.offer(0), d.offer(1)], [0, 1])
        d.complete(1, 1)
        d.complete(0, 0)
        self.assertEqual([d.offer(0), d.offer(1)], [2, 3])

    def test_fewer_jobs_than_lanes(self):
        d = LeadDispatch(4, [4])
        d.begin([])
        self.assertTrue(d.done)
        d.begin([0])
        self.assertEqual(d.offer(0), 0)
        self.assertIsNone(d.offer(1))
        d.complete(0, 0)
        self.assertTrue(d.done)

    def test_mixed_sequence(self):
        for n in (1, 2, 4):
            d = LeadDispatch(n, [1, 3, 200])
            total = 0
            for size in [40, 80, 12, 188, 20, 180, 32, 168, 24, 176, 40, 360, 120]:
                d.begin([2 if j % 2 else j % 3 for j in range(size)])
                seen = []
                while not d.done:
                    active = [(i, d.offer(i)) for i in range(n)]
                    self.assertTrue(any(slot is not None for i, slot in active))
                    for i, slot in reversed(active):
                        if slot is not None:
                            d.complete(i, slot)
                            seen.append(slot)
                self.assertEqual(sorted(seen), list(range(size)))
                self.assertEqual(sum(d.queued_bytes), 0)
                total += len(seen)
            self.assertEqual(total, 1440)


if __name__ == "__main__":
    unittest.main()

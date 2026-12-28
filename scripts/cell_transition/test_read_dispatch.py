"""Normal, synthetic scheduling fixtures. No databases or networking."""
import unittest

from read_dispatch import ReadDispatch


class DispatchTest(unittest.TestCase):
    def test_round_robin(self):
        d = ReadDispatch(2, "rr", [1], [1])
        d.begin([0] * 3)
        self.assertEqual([d.offer(0), d.offer(1)], [0, 1])
        d.complete(1, 1, 1)
        self.assertIsNone(d.offer(1))
        d.complete(0, 0, 1)
        self.assertEqual(d.offer(0), 2)
        self.assertFalse(d.done)
        d.complete(0, 2, 1)
        self.assertTrue(d.done)

    def test_static_byte_placement(self):
        d = ReadDispatch(2, "byte", [5, 4, 3, 2], [1] * 4)
        d.begin([3, 0, 1, 2])
        lanes = [[], []]
        for lane in range(2):
            while (slot := d.offer(lane)) is not None:
                lanes[lane].append(slot)
                d.complete(lane, slot, 1)
        self.assertEqual(lanes, [[1, 0], [2, 3]])
        self.assertTrue(d.done)

    def test_dynamic_update(self):
        d = ReadDispatch(2, "time", [1, 1], [100, 90])
        d.begin([0, 1, 1, 0])
        self.assertEqual((d.offer(0), d.offer(1)), (0, 3))
        d.complete(1, 3, 20)
        self.assertEqual(d.estimates_ns[0], 87)
        self.assertEqual(d.offer(1), 1)
        d.complete(1, 1, 900)
        self.assertEqual(d.estimates_ns[1], 112)
        self.assertEqual(d.offer(1), 2)
        d.complete(1, 2, 112)
        d.complete(0, 0, 87)
        d.begin([0, 1])
        self.assertEqual(d.offer(0), 1)
        self.assertEqual(ReadDispatch(2, "time", [1, 1], [100, 90]).estimates_ns, (100, 90))

    def test_first_short(self):
        d = ReadDispatch(3, "quick", [1] * 3, [90, 20, 30])
        d.begin([2, 1, 0])
        self.assertEqual([d.offer(i) for i in range(3)], [1, 2, 0])
        for i, slot in enumerate((1, 2, 0)):
            d.complete(i, slot, 20)
        d.begin([2, 1, 0])
        self.assertEqual(d.offer(2), 1)

    def test_many_batches_exact_coverage(self):
        for mode in ("rr", "byte", "time", "quick"):
            for n in (1, 4):
                d = ReadDispatch(n, mode, [1, 2, 4], [7, 6, 4])
                total = 0
                for size in [0, 40, 80] + [120] * 11:
                    d.begin([i % 3 for i in range(size)])
                    returned = []
                    while not d.done:
                        issued = [(i, d.offer(i)) for i in range(n)]
                        self.assertTrue(any(s is not None for _, s in issued))
                        for i, slot in reversed(issued):
                            if slot is not None:
                                d.complete(i, slot, 1 + slot % 9)
                                returned.append(slot)
                    self.assertEqual(sorted(returned), list(range(size)))
                    total += len(returned)
                self.assertEqual(total, 1440)


if __name__ == "__main__":
    unittest.main()

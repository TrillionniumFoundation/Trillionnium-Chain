"""Direct household event queues and finite phase enumeration."""
from collections import deque
from fractions import Fraction as F
from itertools import product
import json
import unittest

from client_calendar import Pattern, PATH, compact
import households as h


def events(p, rates, offsets, full, periods):
    population = []
    for r, theta in zip(rates, offsets, strict=True):
        n = 1
        while (n-theta)/r <= p.period * periods:
            population.append((n-theta)/r)
            n += 1
    arrival = deque(sorted(population))
    queue = deque()
    waits, carries = [], []
    for t in range(periods):
        ages = []
        for j in range(1, p.slots+1):
            now = t*p.period + j*p.tick
            while arrival and arrival[0] <= now:
                queue.append(arrival.popleft())
            if j <= p.k and (not full or len(queue) >= p.batch):
                for _ in range(min(len(queue), p.batch)):
                    ages.append(now - queue.popleft())
        waits.append(max(ages, default=F(0)))
        carries.append(len(queue))
    return waits, carries


def shapes():
    for k, e, b in product(range(1,4), range(3), range(1,4)):
        yield Pattern(k, e, b, 2, 1)


class Households(unittest.TestCase):
    def test_equal_households(self):
        for p in shapes():
            for n in [2, 3, 4]:
                if p.k*p.batch % n:
                    continue
                rates = [p.capacity/n] * n
                peak = F(h.swept(p, n, False)["max_cut_wait_s"][1])
                for offsets in product([F(0), F(1,3), F(2,3)], repeat=n):
                    for full in [False, True]:
                        waits, backlog = events(p, rates, offsets, full, 3)
                        self.assertLess(max(waits), h.bound(p, p.capacity, n, full))
                        if not full:
                            self.assertLess(max(waits), peak)
                        if len(set(offsets)) == 1:
                            q, w = h.synchronous(p, n, offsets[0], full)
                            self.assertEqual(backlog, [q]*3)
                            self.assertEqual(waits[1:], [w]*2)
                            self.assertLessEqual(waits[0], w)

    def test_mixed_rates(self):
        for p in shapes():
            for mix in [(F(1,3), F(2,3)), (F(1,4), F(3,4)), (F(1,6), F(1,2))]:
                rates = [p.capacity*x for x in mix]
                for offsets in product([F(0), F(1,7), F(1,2), F(6,7)], repeat=2):
                    for full in [True, False]:
                        waits, backlog = events(p, rates, offsets, full, 6)
                        self.assertLess(max(waits), h.bound(p, sum(rates), 2, full))

    def test_single_stream_identity(self):
        original = json.loads((PATH/"calendar.json").read_bytes())["stationary_at_capacity"]
        merged = h.collect()
        for key, record in merged.items():
            for mode, data in record["1"].items():
                self.assertEqual(data["max_cut_wait_s"], original[key][mode]["max_cut_wait_s"])
                self.assertEqual(data["carry"], original[key][mode]["backlog"])
        self.assertEqual(compact(merged), (PATH/"households.json").read_bytes())

    def test_aligned_real_examples(self):
        # All 512 households arrive just after an open run ends.
        for k, e in [(10, 6), (74, 6), (80, 6), (80, 0)]:
            p = Pattern(k, e)
            r = p.capacity / 512
            tick = k*p.tick + F(1, 1000)
            theta = (-r*tick) % 1
            waits, q = events(p, [r]*512, [theta]*512, False, 2)
            self.assertEqual(max(waits), p.tick*(e+2)-F(1,1000))


if __name__ == "__main__":
    unittest.main(verbosity=2)

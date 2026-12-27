"""Independent per-customer enumeration, closed forms and frozen outputs."""
from collections import deque
from fractions import Fraction as F
from itertools import product
from math import ceil, floor
import unittest

import client_calendar as c


def direct(p, r, theta, end, stop, whole, opening=0):
    # Use integer ticks on an independent event time line and actual FIFO items.
    # The nth receipt is at (n * d - theta_num) * rate_den / ticks_per_second.
    d = theta.denominator
    scale = d * r.numerator
    step = d * r.denominator
    moment = (d - theta.numerator) * r.denominator
    rank = 0
    q = deque((i, 0) for i in range(-opening+1, 1))
    rows = []
    serviced = []
    occupancy = []
    pattern = [True] * p.k + [False] * p.empty
    for j in range(1, end+1):
        tick = j * p.tick * scale
        while j <= stop and moment <= tick:
            rank += 1
            q.append((rank, moment))
            moment += step
        if pattern[(j-1) % len(pattern)] and len(q) >= (p.batch if whole else 1):
            first = q[0][0]
            for i in range(p.batch):
                if not q:
                    break
                n, arrival = q.popleft()
                serviced.append((n, tick - arrival))
            rows.append((j, first, serviced[-1][0]))
        occupancy.append(len(q))
    return rank, rows, serviced, occupancy, scale


def small():
    for k, e, b in product(range(1, 5), range(4), range(1, 4)):
        yield c.Pattern(k, e, b, 2, 2)


def mesh(r):
    # All integer-clock crossing points are i/d. Also check each interval interior.
    return [F(i, 2*r.denominator) for i in range(2*r.denominator)]


class Toy(unittest.TestCase):
    def test_queue_and_bounds(self):
        for p in small():
            for r in [p.capacity/2, p.capacity, p.capacity + F(1, p.period)]:
                for theta, full in product(mesh(r), (False, True)):
                    end = p.slots * 4
                    count, rows, events, pending, unit = direct(p, r, theta, end, end, full)
                    z = c.trace(p, r, theta, end, end, full)
                    self.assertEqual((z.offered, z.groups, z.admitted), (count, tuple(rows), len(events)))
                    self.assertEqual([n for n, w in events], list(range(1, len(events)+1)))
                    if r <= p.capacity:
                        self.assertLess(F(max(w for n, w in events), unit), p.wait_bound(r, full))
                    else:
                        for u in range(1, 5):
                            self.assertGreaterEqual(pending[u*p.slots-1], u)

    def test_initial_stock(self):
        for p in small():
            r = p.capacity
            for theta in mesh(r):
                def all_full(quantity):
                    _, rows, events, _, _ = direct(p, r, theta, p.slots, p.slots, False, quantity)
                    return len(events) == p.batch * p.k
                brute = next(q for q in range(p.batch*p.k+1) if all_full(q))
                self.assertEqual(brute, c.trace(p, r, theta, p.slots, p.slots, True).initial_needed)

    def test_phase_extrema(self):
        for p in small():
            r = p.capacity
            n = p.k * p.batch
            for full in [True, False]:
                data = c.stationary(p, full)
                hits = {str(d): [] for d in c.DEADLINES}
                for theta in mesh(r):
                    end = 3 * p.slots
                    _, _, events, queues, unit = direct(p, r, theta, end, end, full)
                    delays = [w for i, w in events if n < i <= 2*n]
                    self.assertEqual(len(delays), n)
                    gap = p.tick * p.empty * r
                    stock = p.batch * ceil((gap-theta)/p.batch) if full else ceil(gap-theta)
                    self.assertEqual(queues[p.slots-1::p.slots], [stock]*3)
                    self.assertEqual(F(max(delays), unit), p.tick + (stock + theta - 1)/r)
                    for d in c.DEADLINES:
                        for lag in (0, c.LAG):
                            total = sum(w + (p.depth*p.tick + lag)*unit <= d*unit for w in delays)
                            hits[str(d)].append(total)
                self.assertEqual(data["hits"], {k: [min(v), max(v)] for k, v in hits.items()})

    def test_every_slot_placement(self):
        # Start after the last empty queue. Vary the calendar phase independently.
        for p in small():
            pattern = [True] * p.k + [False] * p.empty
            for t in range(p.slots):
                rotated = pattern[t:] + pattern[:t]
                slots = [i for i, flag in enumerate(rotated*5, 1) if flag]
                for j, index in enumerate(slots):
                    self.assertLessEqual(index, j + 1 + p.empty*(1 + j//p.k))


class Calendar(unittest.TestCase):
    def test_actual_shapes(self):
        for k, e in [(10, 6), (74, 6), (80, 6), (80, 0)]:
            p = c.Pattern(k, e)
            for r in set([F(16), F("23.68"), F("25.6"), p.capacity]):
                for theta, whole in product([F(0), F(1, 3), F(999, 1000)], [False, True]):
                    h = 86 if (k,e) == (80,6) else 80
                    for stop in sorted(set([80, h])):
                        offered, items, events, q, unit = direct(p, r, theta, h, stop, whole)
                        z = c.trace(p, r, theta, h, stop, whole)
                        self.assertEqual(z.groups, tuple(items))
                        self.assertEqual((z.offered, z.admitted), (offered, len(events)))
                        self.assertEqual(z.offered-z.admitted, q[-1])
                        self.assertEqual(c.hit(items, p, r, theta, 120, c.LAG),
                                         sum(w <= 54*unit for n, w in events))

    def test_stopped_tail(self):
        p = c.Pattern(80, 6)
        r = p.capacity
        for theta in [F(0), F(99, 100)]:
            # No more customers after tick 80. A partial group cannot fill itself.
            z = c.trace(p, r, theta, 3*p.slots, 80, True)
            self.assertEqual(z.offered-z.admitted, z.offered % p.batch)
            self.assertIn(z.offered-z.admitted, (107, 108))
            self.assertTrue(c.trace(p, r, theta, 3*p.slots, 80, False).admitted == z.offered)

    def test_frozen(self):
        x = c.collect()
        self.assertEqual(c.compact(x), (c.PATH/"calendar.json").read_bytes())
        f = x["finite"]
        self.assertEqual(f["sparse"]["at_rate"]["16"]["full"]["waiting"], [1024]*2)
        self.assertEqual(f["interior"]["at_rate"]["592/25"]["full"]["waiting"], [1536]*2)
        self.assertEqual(f["closed"]["at_rate"]["128/5"]["full"]["waiting"], [0]*2)
        self.assertEqual(f["repeat"]["at_rate"]["128/5"]["full"]["waiting"], [1536]*2)
        self.assertEqual(f["open"]["at_rate"]["128/5"]["full"]["needs_successors"], [1536]*2)


if __name__ == "__main__":
    unittest.main(verbosity=2)

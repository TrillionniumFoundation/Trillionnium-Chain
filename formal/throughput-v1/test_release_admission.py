"""Independent enumeration of all legal whole-request schedules on small inputs."""
from itertools import combinations, product
import unittest

from release_admission import Request, reserve


def brute(requests, workers, ticks, budget):
    pool = [peer for peer, count in enumerate(workers) for _ in range(count)]
    for n in range(len(requests), -1, -1):
        for selected in combinations(range(len(requests)), n):
            if sum(requests[i].response_bytes for i in selected) > budget:
                continue
            jobs = [(i, mask) for i in selected for mask in requests[i].eligible]

            def place(j, sent, received):
                if j == len(jobs):
                    return True
                client, mask = jobs[j]
                for tick in range(ticks):
                    for worker, peer in enumerate(pool):
                        if not mask & (1 << peer):
                            continue
                        if (tick, worker) in sent or (tick, client) in received:
                            continue
                        if place(j+1, sent | {(tick, worker)}, received | {(tick, client)}):
                            return True
                return False

            if place(0, set(), set()):
                return selected


class AdmissionTests(unittest.TestCase):
    def check(self, requests, workers, ticks, budget, expected):
        plan = reserve(requests, workers, ticks, budget)
        self.assertEqual(plan.selected, expected)
        self.assertEqual(plan.response_bytes, sum(requests[i].response_bytes for i in expected))
        self.assertLessEqual(plan.response_bytes, budget)
        pool = [i for i, w in enumerate(workers) for _ in range(w)]
        sent, received, covered = set(), set(), set()
        for r in plan.reservations:
            self.assertIn(r.tick, range(ticks))
            self.assertIn(r.worker, range(len(pool)))
            self.assertEqual(r.peer, pool[r.worker])
            self.assertIn(r.receiver, expected)
            self.assertTrue(requests[r.receiver].eligible[r.unit] & (1 << r.peer))
            sent.add((r.tick, r.worker))
            received.add((r.tick, r.receiver))
            covered.add((r.receiver, r.unit))
        for occupied in (sent, received, covered):
            self.assertEqual(len(occupied), len(plan.reservations))
        self.assertEqual(covered, {(i, u) for i in expected
                                  for u in range(len(requests[i].eligible))})

    def test_enumerated_schedules(self):
        for a, b, c, d in product(range(4), repeat=4):
            requests = (Request((a, b), 3), Request((c,), 2), Request((d,), 2))
            for workers, ticks, budget in product(((1, 1), (0, 2), (2, 1)), (1, 2), (3, 4, 5, 7)):
                self.check(requests, workers, ticks, budget,
                           brute(requests, workers, ticks, budget))

    def test_receiver_and_budget(self):
        clients = (Request((1,)*16, 263119),)*4
        self.check(clients, (4,), 15, 2**40, ())
        self.check(clients, (2,), 16, 789357, (0, 1))
        self.check(clients, (2,), 24, 789357, (0, 1, 2))
        self.check(clients, (3,), 16, 789357, (0, 1, 2))
        self.check(clients, (4,), 16, 789356, (0, 1))
        self.check(clients, (4,), 16, 789357, (0, 1, 2))
        self.check(clients, (4,), 16, 1052476, (0, 1, 2, 3))

    def test_zero_and_partial_cache(self):
        self.check((), (0,), 0, 0, ())
        self.check((Request((), 0), Request((0,), 1)), (0,), 0, 0, (0,))
        self.check((Request((3, 1), 3), Request((1,), 1), Request((2,), 1)),
                   (1, 1), 2, 3, (1, 2))

    def test_large_regular_and_padded_graph(self):
        self.check((Request((1,)*4096, 1),), (12,), 4096, 1, (0,))
        self.check((Request((255,)*32, 1),)*12, (1,)*8, 48, 12, tuple(range(12)))

    def test_invalid_input(self):
        for request, workers, ticks, amount in [
            (Request((True,), 1), (1,), 1, 1), (Request((2,), 1), (1,), 1, 1),
            (Request((), -1), (0,), 0, 0), (Request((), 1), (7, 6), 1, 1),
            (Request((), 0), (1,), -1, 0), (Request((), 0), (1,), 0, False),
        ]:
            with self.assertRaises(ValueError):
                reserve((request,), workers, ticks, amount)


if __name__ == "__main__":
    unittest.main()

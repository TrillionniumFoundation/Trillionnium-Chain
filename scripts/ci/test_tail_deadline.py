"""Enumerate replica choices and check physical-unit lower bounds without flow."""
from itertools import product
from pathlib import Path
import runpy
import unittest

plan = runpy.run_path(str(Path(__file__).with_name("tail_deadline.py")))["plan"]
NS = 10**9


def elapsed(rate, delay, amount):
    return delay - (-amount*NS // rate) if amount else 0


def cost(case, order):
    unit, masks, tail, _, lanes, pools, owner, fixed, reply, pooled = case
    sizes = [unit]*len(masks) + ([tail] if tail else [])
    sent = [0]*len(lanes)
    used = [0]*len(pools)
    for size, j in zip(sizes, order):
        sent[j] += size + reply
        used[owner[j]] += size + pooled
    a = [elapsed(r, d, v+fixed if v else 0) for (r, d), v in zip(lanes, sent)]
    b = [elapsed(r, d, v) for (r, d), v in zip(pools, used)]
    return max(a + b)


class TestTail(unittest.TestCase):
    def prior(self, case, branch):
        unit, masks, tail, _, lanes, pools, owner, fixed, reply, pooled = case
        j = branch["tail_sender"]
        at = branch["minimum_ns"] - 1
        bound = branch["prior"]
        if at < 0:
            self.assertFalse(masks or tail)
            self.assertIsNone(bound)
            return
        if bound["reason"] == "tail":
            self.assertIsNotNone(j)
            leaf = (unit, [], *case[2:])
            self.assertEqual(cost(leaf, [j]), bound["finish_ns"])
            self.assertEqual(bound["finish_ns"], at+1)
            return
        self.assertEqual(bound["reason"], "full")
        subset = bound["sender_mask"]
        self.assertTrue(0 < subset < (1 << len(lanes)))
        needed = sum((m | subset) == subset for m in masks)

        # Count positive numbers of full pieces fitting the prior window.
        # Capping at all demand cannot change a strict shortage.
        def slots(spec, extra, header, selected):
            if selected:
                extra += tail + header
            return sum(elapsed(*spec, extra+k*(unit+header)) <= at
                       for k in range(1, len(masks)+1))

        capacity = 0
        for p, pool in enumerate(pools):
            offered = sum(slots(lane, fixed, reply, i == j)
                          for i, lane in enumerate(lanes)
                          if owner[i] == p and subset >> i & 1)
            limit = slots(pool, 0, pooled, j is not None and owner[j] == p)
            capacity += min(offered, limit)
        self.assertEqual((needed, capacity), (bound["required"], bound["capacity"]))
        self.assertLess(capacity, needed)

    def exhaustive(self, case):
        _, masks, tail, mask, lanes = case[:5]
        replicas = list(masks) + ([mask] if tail else [])
        choices = [[i for i in range(len(lanes)) if m >> i & 1] for m in replicas]
        minima = {}
        for order in product(*choices):
            j = order[-1] if tail else None
            t = cost(case, order)
            minima[j] = min(minima.get(j, t), t)
        answer = plan(*case)
        if not minima:
            self.assertIsNone(answer)
            return
        deadline, order, proof = answer
        self.assertEqual(len(order), len(replicas))
        for j, allowed in zip(order, choices):
            self.assertIn(j, allowed)
        self.assertEqual(cost(case, order), deadline)
        self.assertEqual(deadline, min(minima.values()))
        if tail:
            self.assertEqual(order[-1], min(minima, key=lambda j: (minima[j], j)))
        self.assertEqual(len(proof["branches"]), len(minima))
        self.assertEqual({b["tail_sender"]: b["minimum_ns"] for b in proof["branches"]}, minima)
        for branch in proof["branches"]:
            self.prior(case, branch)
        return deadline

    def test_no_demand_tail_only_and_missing(self):
        topology = ([(NS, 2), (2*NS, 3)], [(NS, 1)], [0, 0], 5, 2, 4)
        self.assertEqual(self.exhaustive((8, [], 0, 0, *topology)), 0)
        self.assertEqual(self.exhaustive((8, [], 2, 3, *topology)), 8)
        self.exhaustive((8, [0], 2, 3, *topology))
        self.exhaustive((8, [1], 2, 0, *topology))

    def test_pool_example(self):
        common = (10, [1, 3, 2], 3, 3, [(NS, 0)]*2)
        self.assertEqual(self.exhaustive((*common, [(NS, 0)]*2, [0, 1], 1, 2, 0)), 25)
        self.assertEqual(self.exhaustive((*common, [(NS, 0)], [0, 0], 1, 2, 0)), 33)

    def test_all_two_sender_masks(self):
        lanes = [(3*NS, 2), (2*NS, 0)]
        for n in range(3):
            for masks in product(range(1, 4), repeat=n):
                for tail in range(4):
                    for mask in (range(1, 4) if tail else [0]):
                        args = (4, masks, tail, mask, lanes)
                        self.exhaustive((*args, [(2*NS, 1)], [0, 0], 1, 0, 3))
                        self.exhaustive((*args, [(NS, 0), (4*NS, 2)], [0, 1], 0, 2, 1))

    def test_all_three_sender_masks(self):
        lanes = [(5*NS, 0), (2*NS, 1), (7*NS, 2)]
        pools = [(3*NS, 3), (8*NS, 0)]
        for n in range(3):
            for masks in product(range(1, 8), repeat=n):
                for mask in range(8):
                    self.exhaustive((9, masks, 4 if mask else 0, mask,
                                     lanes, pools, [0, 1, 0], 3, 2, 5))

    def test_rounding_on_and_across_a_deadline(self):
        specs = ([(3*NS, 0), (7*NS, 0)], [(7*NS, 0)], [0, 0], 1, 0, 0)
        self.assertEqual(self.exhaustive((2, [1], 0, 0, *specs)), 1)
        self.assertEqual(self.exhaustive((3, [1], 0, 0, *specs)), 2)

    def test_high_indices(self):
        lanes = [(NS, 0)]*64
        pools = [(NS, 1)]*64
        owner = list(range(64))
        case = (13, [1 << 63], 5, (1 << 64)-1, lanes, pools, owner, 1, 1, 0)
        self.assertEqual(self.exhaustive(case), 15)
        masks = [1 << j for j in range(64)]
        case = (13, masks, 5, 1 << 63, lanes, pools, owner, 1, 1, 0)
        self.assertEqual(self.exhaustive(case), 21)

    def test_large_integers(self):
        k = 2**89
        case = (k+1, [3, 6, 5, 1], k-1, 7,
                [(k+5, k), (k+7, k), (k+9, k+1)],
                [(k+11, k+3), (k+13, k)], [0, 0, 1], k+5, 11, 7)
        self.assertGreater(self.exhaustive(case), k)


if __name__ == "__main__":
    unittest.main()

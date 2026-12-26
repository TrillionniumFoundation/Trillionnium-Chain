"""Checks with an independent integer clock and complete source-bound traces."""
import copy
from itertools import product
import json
import unittest
from replay import TRACES, inputs, validate
from schedule import byte_frontier, fixed, grid, timeline
from verify import metrics


def tick(service, lengths, p, w, cap):
    """Dispatch each stage only on a free clock tick, with explicit return events."""
    n = len(service)
    starts, encoded, sent, checked = [], [], [], []
    outstanding = []
    for t in range(100):
        outstanding = [j for j in outstanding if j >= len(checked) or checked[j]+p > t]
        i = len(starts)
        if (i < n and (not encoded or encoded[-1] <= t) and len(outstanding) < w
                and sum(lengths[j] for j in outstanding)+lengths[i] <= cap):
            starts.append(t)
            encoded.append(t+service[i][0])
            outstanding.append(i)
        i = len(sent)
        if i < len(encoded) and encoded[i] <= t and (not sent or sent[-1] <= t):
            sent.append(t+service[i][1])
        i = len(checked)
        if i < len(sent) and sent[i]+p <= t and (not checked or checked[-1] <= t):
            checked.append(t+service[i][2])
        if len(checked) == n:
            return starts, checked
    raise ArithmeticError("integer trace horizon exceeded")


class Schedule(unittest.TestCase):
    def test_constant_formula(self):
        self.assertEqual(grid(), 11520)
        self.assertEqual(fixed(6, 1, 1, 1, 5, 1), 73)

    def test_dispatch(self):
        count = 0
        for v in product((1, 2), repeat=9):
            items = (v[:3], v[3:6], v[6:])
            for p, w, cap, lengths in product((0,1), (1,2,3), range(3,7), ((3,2,1), (1,3,2))):
                rows = timeline(items, p, w, lengths, cap)
                expected = tick(items, lengths, p, w, cap)
                self.assertEqual(([r[0] for r in rows], [r[-1] for r in rows]), expected)
                count += 1
        self.assertEqual(count, 24576)

    def test_capacity_threshold(self):
        s = [(1, 1, 2)]*4
        sizes = [7, 3, 1, 2]
        for delay in range(9):
            best = timeline(s, delay, 4)[-1][-1]
            feasible = [cap for cap in range(7,14)
                        if 99*timeline(s, delay, 4, sizes, cap)[-1][-1] <= 100*best]
            self.assertEqual(min(feasible), byte_frontier(s, sizes, delay, best))

    def test_limits(self):
        with self.assertRaises(ValueError):
            timeline([(1, 2, 3)], 0, 0)
        with self.assertRaises(ValueError):
            timeline([(1, 2, 3)], 0, 1, [700], 699)

    def test_byte_intervals_and_overlap(self):
        rows = [[0,1,2,3,4,5,6,7], [2,3,4,7,8,9,10,11]]
        result = metrics(rows, [5,4], 2)
        self.assertEqual(result["peak_outstanding_bytes"], 9)
        self.assertEqual(result["peak_encoded_waiting_bytes"], 5)
        self.assertEqual(result["overlap_ns"], 1)


class Native(unittest.TestCase):
    def setUp(self):
        self.obj = json.loads(TRACES[0].read_bytes())

    def test_public_pins(self):
        inputs()
        for batch, p in zip((64, 256), TRACES):
            validate(json.loads(p.read_bytes()), batch)

    def test_credits_and_confirmation(self):
        sample = copy.deepcopy(self.obj)
        sample["trials"][0][2]["rows"][1][0] = sample["trials"][0][2]["rows"][0][2]
        with self.assertRaises(ValueError):
            validate(sample, 64)
        self.obj["trials"][0][-1] -= 1
        with self.assertRaises(ValueError):
            validate(self.obj, 64)

    def test_resume(self):
        self.obj["pauses"][2][1]["discard"].pop()
        with self.assertRaises(ValueError):
            validate(self.obj, 64)


if __name__ == "__main__":
    unittest.main()

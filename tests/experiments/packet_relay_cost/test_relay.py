import json
import unittest
from collections import Counter
from verify import HERE, SHIFTS, evaluate, sizes


class TestRelay(unittest.TestCase):
    def test_wire_boundary(self):
        count = 0
        for n in range(1, 257):
            base = sum(sizes(n, 0, False))
            for hits in range(n+1):
                miss = n-hits
                other = sum(sizes(n, hits, True))
                self.assertEqual(base-other, 169*n-203*miss-7*int(miss > 0))
                self.assertEqual(base > other, hits > (34*n+7)//203)
                self.assertEqual(other+hits*201-base, 32*n+2*miss+7*int(miss > 0))
                count += 1
        self.assertEqual(count, 33152)
        self.assertEqual(sizes(0, 0, False), sizes(0, 0, True))

    def test_fixed_order(self):
        orders = [[(r+s) % 6 for s in SHIFTS] for r in range(6)]
        self.assertTrue(all(sorted(v) == list(range(6)) for v in zip(*orders)))
        seen = Counter(pair for order in orders for pair in zip(order, order[1:]))
        self.assertEqual(seen, {(a, b): 1 for a in range(6) for b in range(6) if a != b})

    def test_parameters(self):
        for args in [(0, 1, True), (False, 0, True), (3, -1, True), (257, 1, True), (1, 0, 1)]:
            with self.assertRaises(ValueError):
                sizes(*args)

    def test_measured(self):
        out = evaluate(HERE/"observations")
        self.assertEqual(out, json.loads((HERE/"summary.json").read_bytes()))
        self.assertFalse(out["production"])
        for load in ("64", "256"):
            group = out["observations"][load]
            self.assertTrue(all(v["full_minus_total"] < 0 for k, v in group.items() if k != "full"))
            self.assertEqual(group["warm_ids"]["repairs"], 0)
            self.assertEqual(group["cold_ids"]["repairs"], 10)
            self.assertEqual(group["warm_full"]["relay"], group["full"]["relay"])


if __name__ == "__main__":
    unittest.main()

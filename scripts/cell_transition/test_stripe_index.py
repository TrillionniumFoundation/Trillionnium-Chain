"""Positive interoperability examples for the PB90-1 index."""
from itertools import product
import unittest

from member_stripe import digest, manifest
from stripe_batch import compact, pack
from stripe_index import choose, recover, requests, view_sizes, views


def series(lengths):
    common = [bytes([i]) * n for i, n in enumerate(lengths[:9])]
    versions = [common + [bytes([20+i]) * n] for i, n in enumerate(lengths[9:])]
    cats = [manifest(0, [(i, len(b), digest(b)) for i, b in enumerate(items)])
            for items in versions]
    entries = cats[0] + compact(cats[0], cats[2]) + compact(cats[0], cats[1])
    chunks = [pack(items if i == 0 else items[-1:]) for i, items in enumerate(versions)]
    original = [entries + b"".join(chunk[d] for chunk in chunks) for d in range(3)]
    return original, versions[2], digest(cats[0]), digest(cats[2])


class TestStripeIndex(unittest.TestCase):
    def test_shapes(self):
        for first, a, b, c in product((2, 3), repeat=4):
            lengths = [first] * 9 + [a, b, c]
            original, expected, anchor, pin = series(lengths)
            for mask in range(12):
                mirrors = views(lengths, mask, expected, pin=pin)
                self.assertEqual(tuple(len(mirrors.get(i, b"")) for i in range(3)),
                                 view_sizes(lengths, mask))
                for missing, policy in product(range(3), ("published", "project", "derive")):
                    seen = []

                    def read(d, source, start, count):
                        self.assertNotEqual(d, missing)
                        seen.append((d, source, start, count))
                        store = original if source == "volume" else mirrors
                        return store[d][start:start+count]

                    got = recover(lengths, missing, read, pin=pin, anchor_pin=anchor,
                                  policy=policy, mask=mask)
                    self.assertEqual(expected, got)
                    self.assertEqual(tuple(seen), requests(lengths, missing, policy=policy, mask=mask))
                    directory = {"published": 428, "project": 356, "derive": 0}[policy]
                    self.assertEqual(sum(s[3] for s in seen), sum(map(len, expected)) + directory)

    def test_costs(self):
        lengths = (7, 8195, 31, 28, 9, 10, 11, 12, 13, 2101, 2080, 2104)
        self.assertEqual(choose(lengths, [1]*3)["payload"], 32544)
        for budget, mask, calls in [(0, 0, 13), (1058, 8, 12), (15633, 7, 6)]:
            answer = choose(lengths, [10]*3, budget=budget, rpc=500, policies=("derive",))
            self.assertEqual((answer["mask"], answer["reads"]), (mask, calls * 10))
        for rpc, policy in [(71, "project"), (73, "published")]:
            answer = choose(lengths, [1]*3, rpc=rpc, policies=("published", "project"))
            self.assertEqual(answer["policy"], policy)


if __name__ == "__main__":
    unittest.main()

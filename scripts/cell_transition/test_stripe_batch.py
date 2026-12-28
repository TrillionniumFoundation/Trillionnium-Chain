"""Deterministic positive fixtures. No model or private data."""
import itertools
import unittest

from member_stripe import digest, manifest
from stripe_batch import compact, expand, fetch_members, pack


def catalog(items):
    return manifest(0, [(i, len(v), digest(v)) for i, v in enumerate(items)])


class StripeBatchTest(unittest.TestCase):
    def test_anchor_and_two_updates(self):
        rows = [bytes([i]) * (i+1) for i in range(10)]
        anchor = catalog(rows)
        for v in (17, 23):
            target = catalog(rows[:-1]+[bytes([v])*10])
            record = compact(anchor, target)
            self.assertEqual((len(anchor), len(record)), (356, 72))
            self.assertEqual(expand(record, digest(target), anchor), target)
        self.assertEqual(expand(anchor, digest(anchor)), anchor)
        noop = compact(anchor, anchor)
        self.assertEqual(expand(noop, digest(anchor), anchor), anchor)

    def test_full_representation(self):
        a = catalog([b"a"]*10)
        b = catalog([b"b"]*10)
        self.assertEqual(compact(a, b), b)
        self.assertEqual(expand(b, digest(b)), b)

    def test_two_reads_for_complete_segment(self):
        items = [b"1", b"ab", b"def", b"2", b"ghi", b"jklmno"]
        for missing in range(3):
            calls = self.exercise(items, list(range(len(items))), missing)
            self.assertEqual(len(calls), 2)

    def test_gap_and_duplicates(self):
        items = [b"ab", b"cde", b"fg", b"hi"]
        for missing in range(3):
            self.exercise(items, [3, 0, 2, 0], missing)

    def test_all_small_member_sets(self):
        for sizes in itertools.product((1, 2, 3, 4), repeat=3):
            items = [bytes([i+1])*n for i,n in enumerate(sizes)]
            for mask in range(8):
                for missing in range(3):
                    self.exercise(items, [i for i in range(3) if mask & (1<<i)], missing)

    def exercise(self, items, selected, missing):
        values = pack(items)
        lengths = list(map(len, items))
        even, odd, tails = [], [], []
        for i,n in enumerate(lengths):
            even += [i]*((n+1)//2)
            odd += [i]*(n//2)
            tails += [i]*(n%2)
        labels = [even, odd, odd+tails]
        calls = []

        def read(d, start, count):
            self.assertNotEqual(d, missing)
            self.assertGreater(count, 0)
            self.assertTrue(set(labels[d][start:start+count]).issubset(selected))
            calls.append((d, start, count))
            return values[d][start:start+count]

        result = fetch_members(lengths, selected, missing, read)
        self.assertEqual(result, [items[j] for j in selected])
        self.assertEqual(sum(c for d,a,c in calls), sum(lengths[j] for j in set(selected)))
        return calls


if __name__ == "__main__":
    unittest.main()

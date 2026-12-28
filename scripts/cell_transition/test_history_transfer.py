"""Positive replay of small approved inputs with ordinary persistent history."""
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cell_transition import _project
from history_store import History
from history_transfer import plan
from test_cell_transition import SIZE, fixture


class Pricing(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "releases.sqlite"
        self.history = History.create(self.path, 2 << 20, 10)
        self.a, self.b = fixture(), fixture(67, 3)

    def verify(self, prior, source, ranges):
        wire, pin, fetch = source
        previous = self.path.read_bytes()
        result = plan(self.history, prior, (wire, pin), ranges, probability=1)
        self.assertEqual(previous, self.path.read_bytes())
        got = []
        def count(key):
            got.append(key)
            return fetch(key)

        added = self.history.append([p for _, p in prior], [(wire, pin)], count)
        self.assertEqual((result["full_new_parts"], result["full_new_bytes"],
                          result["full_new_wire_bytes"]),
                         (added.new_parts, added.new_bytes, added.new_wire_bytes))
        self.assertEqual(added.new_parts, len(got))
        self.assertEqual(added.new_bytes, sum(k.size for k in got))
        self.assertEqual(int(result["transport"]["value"]), added.new_bytes)
        self.history = History(self.path, 2 << 20, 10)
        self.assertEqual(self.history.read(added.last, pin).pin, pin)
        return result

    def test_cold_change_and_rollback(self):
        a = self.verify([], self.a, [])
        self.assertEqual((a["retained_positions"], a["full_new_bytes"]), (0, 4 * SIZE))
        b = self.verify([self.a[:2]], self.b, [])
        self.assertEqual((b["retained_positions"], b["full_new_bytes"]), (9, SIZE))
        c = self.verify([self.a[:2], self.b[:2]], self.a, [])
        self.assertEqual(c["retained_positions"], 12)
        self.assertEqual(c["full_new_wire_bytes"], 0)

    def test_overlaps_share_a_piece(self):
        member = _project(*self.a[:2])[1]
        queries = [(member.locator, 3, 10), (member.locator, 7, 11)]
        for duplicate, fee in product((1, 2), (0, 512)):
            p = plan(self.history, [], self.a[:2], queries * duplicate,
                     fee=fee, probability=0)
            self.assertEqual(p["transport"]["selected"]["now"], [16384, 1])
            self.assertEqual(int(p["transport"]["value"]), 16384 + fee)
        self.verify([], self.a, queries)

    def test_old_prefix_does_not_credit_later_writes(self):
        self.verify([], self.a, [])
        self.verify([self.a[:2]], self.b, [])
        old = plan(self.history, [self.a[:2]], self.b[:2], [])
        new = plan(self.history, [self.a[:2], self.b[:2]], self.b[:2], [])
        self.assertEqual((old["full_new_bytes"], new["full_new_bytes"]), (SIZE, 0))

    def test_metadata_only_change(self):
        self.verify([], self.a, [])
        c = self.verify([self.a[:2]], fixture(21, 4), [])
        self.assertGreater(c["full_new_wire_bytes"], 0)
        self.assertEqual(c["full_new_bytes"], 0)


if __name__ == "__main__":
    unittest.main()

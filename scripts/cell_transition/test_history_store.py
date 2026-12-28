"""Positive development fixtures for retained historical reads."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import combinations
from pathlib import Path
import tempfile
import unittest

from history_store import History
from test_cell_transition import fixture, SIZE


class HistoricalRead(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.versions = [fixture(), fixture(84, 3), fixture(101, 4)]
        cls.seq = [cls.versions[i] for i in [0, 1, 2, 1, 0]]
        cls.pins = [p for _, p, _ in cls.seq]
        cls.budget = 6 * SIZE + sum(len(w) for w, _, _ in cls.versions)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)

    def source(self, key):
        for _, _, get in self.versions:
            try:
                return get(key)
            except KeyError:
                continue
        raise AssertionError("expected fixture key")

    def collect(self, db, start, end):
        return db.append(self.pins[:start], [r[:2] for r in self.seq[start:end]], self.source)

    def check_view(self, view, i):
        self.assertEqual((view.revision, view.pin), (i, self.pins[i - 1]))
        self.assertEqual(len(view.files), 4)
        expected = [bytes((s + j % 251) % 256 for j in range(SIZE))
                    for s in [11, 12, 22, (21, 84, 101, 84, 21)[i - 1]]]
        self.assertEqual(sorted(map(b"".join, view.files.values())), sorted(expected))

    def test_all_batch_partitions(self):
        cases = 0
        for n in range(5):
            for cuts in combinations(range(1, 5), n):
                db = History.create(self.base / str(cases), self.budget, 5)
                start, size = 0, 0
                for stop in (*cuts, 5):
                    a = self.collect(db, start, stop)
                    self.assertEqual((a.first, a.last), (start + 1, stop))
                    size += a.new_bytes + a.new_wire_bytes
                    self.assertEqual(size, a.total_logical_bytes)
                    db = History(db.path, self.budget, 5)
                    self.check_view(db.read(stop, self.pins[stop - 1]), stop)
                    start = stop
                self.assertEqual(size, self.budget)
                for i in range(5, 0, -1):
                    self.check_view(db.read(i, self.pins[i - 1]), i)
                cases += 1
        self.assertEqual(cases, 16)

    def test_reselect_without_fetch(self):
        h = History.create(self.base / "same", self.budget, 5)
        self.collect(h, 0, 3)
        added = h.append(self.pins[:3], [r[:2] for r in self.seq[3:]], self.fail)
        self.assertEqual((added.new_parts, added.new_bytes, added.new_wire_bytes), (0, 0, 0))
        self.check_view(h.read(5, self.pins[0]), 5)

    def test_immutable_prior_reader(self):
        h = History.create(self.base / "immutable", self.budget, 5)
        self.collect(h, 0, 1)
        old = h.read(1, self.pins[0])
        self.collect(h, 1, 5)
        self.check_view(old, 1)
        self.check_view(h.read(5, self.pins[-1]), 5)

    def test_concurrent_readers(self):
        h = History.create(self.base / "shared", self.budget, 5)
        self.collect(h, 0, 5)
        original = sha256(h.path.read_bytes()).digest()
        order = [1, 4, 3, 2, 5, 5, 4, 1]
        with ThreadPoolExecutor(max_workers=3) as pool:
            results = pool.map(lambda i: h.read(i, self.pins[i-1]), order)
            for i, result in zip(order, results, strict=True):
                self.check_view(result, i)
        self.assertEqual(sha256(h.path.read_bytes()).digest(), original)


if __name__ == "__main__":
    unittest.main()

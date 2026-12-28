"""Positive HCX1 cross-boundary reads with independently pinned HCT1 releases."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from catalog_view import Catalogs, describe
from member_select import serve
from member_stream import FrozenSources


def child(g):
    values = tuple(bytes([11*g+i])*(i+1) for i in range(10))
    wire = b"HCT1\x00\x0a" + b"".join(bytes([i])+len(v).to_bytes(2, "big")+sha256(v).digest()
                                     for i, v in enumerate(values))
    return g, wire, sha256(wire).hexdigest(), values


class TestCatalogView(unittest.TestCase):
    def setUp(self):
        children = [child(g) for g in range(4)]
        self.plans = {}
        for versions in ((0, 1, 2), (3, 2, 0)):
            entries = [children[g] for g in versions]
            raw = describe(e[:3] for e in entries)
            self.plans[sha256(raw).hexdigest()] = (raw, entries, b"".join(b for e in entries for b in e[3]))
        self.first, self.second = self.plans
        self.views = Catalogs(authorize=self.approved, max_parts=3)
        self.pools = {d: FrozenSources(domain=d, chunk=5, capacity=220, handles=4,
                                     authorize=lambda d, g, p: children[g][2] == p) for d in range(3)}
        self.handles = {}
        for d, pool in self.pools.items():
            self.addCleanup(pool.close)
            for g, wire, pin, values in children:
                self.handles[d, g] = pool.open(release=g, pin=pin, wire=wire, members=values)

    def approved(self, pin, part):
        _, entries, _ = self.plans[pin]
        if part is None:
            return True
        expected = entries[part.index]
        return expected[0] == part.release and expected[2] == part.pin

    def exchange(self, pin, part, requests):
        self.assertTrue(self.approved(pin, part))
        g, wire, digest, values = self.plans[pin][1][part.index]
        out = []
        for d, query in requests:
            if query[:4] == b"TRQ1":
                out.append(serve(query, domain=d, release=g, pin=digest,
                                 wire=wire, read=values.__getitem__))
            else:
                out.append(self.handles[d, g].serve(query))
        return out

    def select(self, pin):
        self.views.select(self.plans[pin][0], pin)
        return self.views.capture()

    def fetch(self, view, start, stop, pair=(2, 1), switch=None):
        buffer = BytesIO()

        def write(b):
            self.assertLessEqual(len(b), 5)
            if switch and not buffer.tell():
                self.select(switch)
            return buffer.write(b)

        r = view.read(start, stop, chunk=5, pair=pair, serial=9, exchange=self.exchange, write=write)
        self.assertEqual(buffer.getvalue(), self.plans[view.pin][2][start:stop])
        self.assertEqual(r.delivered, stop-start)
        return r

    def test_member_and_catalog_boundaries(self):
        view = self.select(self.first)
        for pair in ((1, 2), (0, 2), (0, 1)):
            r = self.fetch(view, 54, 56, pair)
            self.assertEqual((2, 2, 11), (r.parts, r.members, r.verified))
            r = self.fetch(view, 49, 114, pair)
            self.assertEqual((3, 14, 71), (r.parts, r.members, r.verified))

    def test_held_view_and_rollback(self):
        early = self.select(self.first)
        self.fetch(early, 3, 163, switch=self.second)
        late = self.views.capture()
        self.fetch(late, 15, 160, switch=self.first)
        self.fetch(early, 0, 165)
        self.fetch(late, 0, 165)
        current = self.views.capture()
        self.assertEqual((1, 2, 3), (early.epoch, late.epoch, current.epoch))
        self.assertEqual(current.pin, early.pin)
        self.assertEqual(self.select(self.first).epoch, 3)

    def test_exact_end_and_empty(self):
        view = self.select(self.first)
        self.assertEqual(1, self.fetch(view, view.size-1, view.size).members)
        for a in (0, 7, 55, 165):
            self.assertEqual(0, self.fetch(view, a, a).calls)

    def test_exhaustive_intervals_at_one_join(self):
        view = self.select(self.first)
        for a in range(44, 65):
            for b in range(a, 66):
                self.fetch(view, a, b)


if __name__ == "__main__":
    unittest.main(testRunner=unittest.TextTestRunner(stream=sys.stdout, verbosity=2))

"""Positive cross-page reads with real HCX1, HCT1 and two approved stripe sources."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from catalog_view import CacheLimits
from paged_catalog import PageBook, paginate
import test_catalog_view as original


class Pages(unittest.TestCase):
    def setUp(self):
        self.ref = original.TestCatalogView()
        self.ref.setUp()
        self.addCleanup(self.ref.doCleanups)
        self.loads = []
        self.auth = []
        self.original = dict(self.ref.plans)
        self.prepare(1, 2)

    def prepare(self, width, keep):
        self.plans = {}
        for old, (raw, entries, expected) in self.original.items():
            parent, pages = paginate(raw, old, width)
            pin = sha256(parent).hexdigest()
            self.plans[pin] = (parent, pages, expected)
            for i, wire in enumerate(pages):
                sub = entries[i*width:(i+1)*width]
                self.ref.plans.setdefault(sha256(wire).hexdigest(), (wire, sub, None))
        self.first, self.second = self.plans
        self.book = PageBook(authorize=self.approve, max_pages=3, max_parts=width, keep_pages=keep,
                             cache=CacheLimits(payload_bytes=110, windows=20, catalogs=2))

    def approve(self, pin, page, part):
        self.auth.append((pin, page, part))
        if page is None:
            return pin in self.plans and part is None
        if self.plans[pin][1][page.index] != self.ref.plans[page.pin][0]:
            return False
        return self.ref.approved(page.pin, part)

    def load(self, pin, page):
        self.assertTrue(self.approve(pin, page, None))
        self.loads.append((pin, page.index))
        raw = self.plans[pin][1][page.index]
        self.assertEqual(len(raw), page.length)
        return raw

    def exchange(self, pin, page, part, requests):
        self.assertTrue(self.approve(pin, page, part))
        return self.ref.exchange(page.pin, part, requests)

    def select(self, pin):
        self.book.select(self.plans[pin][0], pin)
        return self.book.capture()

    def read(self, view, a, b, switch=None):
        sink = BytesIO()

        def write(data):
            if not sink.tell() and switch:
                self.select(switch)
            return sink.write(data)

        r = view.read(a, b, pair=(0, 2), serial=7, chunk=5, fetch=self.load,
                      exchange=self.exchange, write=write)
        self.assertEqual(self.plans[view.pin][2][a:b], sink.getvalue())
        self.assertEqual(b-a, r.delivered)
        return r

    def test_only_intersecting_pages(self):
        view = self.select(self.first)
        r = self.read(view, 55, 110)
        self.assertEqual((1, 1, 49, 10), (r.pages, r.page_loads, r.page_bytes, r.members))
        self.assertEqual([(view.pin, 1)], self.loads)
        self.auth.clear()
        r = self.read(view, 54, 56)
        self.assertEqual((2, 1), (r.pages, r.page_loads))
        self.auth.clear()
        r = self.read(view, 54, 56)
        self.assertEqual((0, 0, 0), (r.page_loads, r.calls, r.verified))
        self.assertEqual({0, 1}, {p.index for _, p, c in self.auth if c is not None})

    def test_held_and_reselected(self):
        early = self.select(self.first)
        self.read(early, 51, 163, self.second)
        late = self.book.capture()
        self.read(late, 54, 150, self.first)
        self.read(early, 0, 165)
        self.read(late, 0, 165)
        current = self.book.capture()
        self.assertEqual((1, 2, 3), (early.epoch, late.epoch, current.epoch))
        self.assertEqual(self.first, current.pin)
        self.assertEqual(3, self.select(self.first).epoch)

    def test_clear_and_reopen(self):
        a = self.select(self.first)
        b = self.select(self.second)
        self.read(a, 0, 10)
        self.read(b, 0, 10)
        self.assertEqual((2, 98), self.book.retained())
        self.book.clear_cache(a.pin)
        self.assertEqual(0, self.read(b, 0, 10).page_loads)
        self.assertEqual(1, self.read(a, 0, 10).page_loads)
        self.book.clear_cache()
        self.assertEqual((0, 0), self.book.retained())

    def test_short_final_page(self):
        self.prepare(2, 1)
        view = self.select(self.second)
        r = self.read(view, 0, 165)
        self.assertEqual((2, 139), (r.pages, r.page_bytes))
        self.assertEqual((1, 49), self.book.retained())
        self.assertEqual(1, self.read(view, 90, 109).page_loads)
        self.assertEqual((1, 90), self.book.retained())

    def test_unretained_and_empty_ranges(self):
        self.prepare(2, 0)
        view = self.select(self.first)
        for a in (0, 55, 110, 165):
            self.assertEqual(0, self.read(view, a, a).pages)
        for _ in range(2):
            r = self.read(view, 109, 111)
            self.assertEqual((2, 2, 2), (r.parts, r.pages, r.page_loads))
        self.assertEqual((0, 0), self.book.retained())


if __name__ == "__main__":
    unittest.main(testRunner=unittest.TextTestRunner(stream=sys.stdout, verbosity=2))

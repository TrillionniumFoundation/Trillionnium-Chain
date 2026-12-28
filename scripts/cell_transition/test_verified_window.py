"""Positive approved warm reads against the original cross-catalog test fixture."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from catalog_view import CacheLimits, Catalogs
import test_catalog_view as original


class TestVerifiedWindow(unittest.TestCase):
    def setUp(self):
        self.ref = original.TestCatalogView()
        self.ref.setUp()
        self.addCleanup(self.ref.doCleanups)
        self.approvals = []
        self.first = self.ref.first
        self.second = self.ref.second

    def capture(self, budget=2, windows=2, catalogs=2, whole=False):
        def approve(pin, part):
            self.approvals.append((pin, None if part is None else part.index))
            return self.ref.approved(pin, part)
        limits = CacheLimits(budget, windows, catalogs, whole)
        self.ref.views = Catalogs(authorize=approve, max_parts=3, cache=limits)
        return self.ref.select(self.first)

    def test_exact_fit_and_contained_reads(self):
        view = self.capture()
        cold = self.ref.fetch(view, 54, 56)
        self.approvals.clear()
        warm = self.ref.fetch(view, 54, 56, pair=(0, 1))
        self.assertEqual((cold.delivered, cold.verified), (2, 11))
        self.assertEqual((warm.calls, warm.binary, warm.verified), (0, 0, 0))
        self.assertEqual((warm.parts, warm.members, warm.delivered), (2, 2, 2))
        self.assertEqual({None, 0, 1}, {i for _, i in self.approvals})
        self.assertEqual(0, self.ref.fetch(view, 55, 56).calls)
        state = self.ref.views.cache_info()
        self.assertEqual((2, 712, 3), (state["payload_bytes"], state["catalog_bytes"], state["window_hits"]))

    def test_independent_metadata_and_payload_limits(self):
        meta = self.capture(0, 0, 2)
        self.ref.fetch(meta, 54, 56)
        self.assertEqual(11, self.ref.fetch(meta, 54, 56).verified)
        self.assertEqual(2, self.ref.views.cache_info()["catalog_hits"])
        body = self.capture(2, 2, 0)
        self.ref.fetch(body, 54, 56)
        r = self.ref.fetch(body, 54, 56)
        self.assertEqual((r.calls, r.binary, r.verified), (2, 896, 0))

    def test_accounted_evictions(self):
        for budget, windows in ((1, 2), (2, 1)):
            view = self.capture(budget, windows, 1)
            self.ref.fetch(view, 54, 56)
            self.assertEqual(11, self.ref.fetch(view, 54, 56).verified)
            state = self.ref.views.cache_info()
            self.assertEqual((1, 1, 356), (state["windows"], state["payload_bytes"], state["catalog_bytes"]))
            self.assertEqual((3, 3), (state["window_evictions"], state["catalog_evictions"]))

    def test_shifted_read(self):
        exact = self.capture(11)
        self.ref.fetch(exact, 54, 56)
        self.assertEqual(10, self.ref.fetch(exact, 53, 56).verified)
        full = self.capture(11, whole=True)
        self.ref.fetch(full, 54, 56)
        self.assertEqual(0, self.ref.fetch(full, 53, 56).calls)
        self.assertEqual(11, self.ref.views.cache_info()["payload_bytes"])

    def test_captured_view_rollback_and_drops(self):
        a = self.capture(4, 4, 4)
        self.ref.fetch(a, 54, 56, switch=self.second)
        b = self.ref.views.capture()
        self.assertEqual(11, self.ref.fetch(b, 54, 56, switch=self.first).verified)
        current = self.ref.views.capture()
        self.assertEqual((1, 2, 3), (a.epoch, b.epoch, current.epoch))
        self.assertEqual(0, self.ref.fetch(current, 54, 56).calls)
        self.ref.views.clear_cache(self.first)
        self.assertEqual(0, self.ref.fetch(b, 54, 56).calls)
        self.assertEqual(11, self.ref.fetch(a, 54, 56).verified)
        self.ref.views.clear_cache()
        state = self.ref.views.cache_info()
        self.assertEqual((0, 0), (state["catalog_bytes"], state["payload_bytes"]))
        self.assertEqual(11, self.ref.fetch(b, 54, 56).verified)


if __name__ == "__main__":
    unittest.main(testRunner=unittest.TextTestRunner(stream=sys.stdout, verbosity=2))

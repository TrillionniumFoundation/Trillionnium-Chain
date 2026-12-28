"""Exercise independent release choices on the catalog test fixture."""
from hashlib import sha256
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_catalog_view as catalog_fixture
from readout import Selection, assemble, RowUpdate, update_rows


class TestReadout(unittest.TestCase):
    def setUp(self):
        self.fixture = f = catalog_fixture.TestCatalogView()
        self.addCleanup(f.doCleanups)
        f.setUp()
        self.first = f.select(f.first)
        self.approved = set()
        self.checks = []

    def check_choice(self, view, start, *, size=55, prefix=None, switch=False):
        f = self.fixture
        source = f.plans[view.pin][2]
        expected = source[:size]+source[start:start+55]
        opt = Selection(view.pin, size, start, start+55, sha256(expected).hexdigest())
        self.approved.add((view.epoch, opt))

        def allow(epoch, choice):
            self.checks.append((epoch, choice))
            return (epoch, choice) in self.approved

        def exchange(pin, part, requests):
            if switch and f.views.capture().pin == f.first:
                f.select(f.second)
            return f.exchange(pin, part, requests)

        for gap in range(3):
            count = len(self.checks)
            res = assemble(view, opt, approve=allow, limit=len(expected),
                           pair=(i for i in range(3) if i != gap), serial=13,
                           chunk=5, exchange=exchange, prefix=prefix)
            self.assertEqual(self.checks[count:], [(view.epoch, opt)]*2)
            self.assertEqual((res.epoch, res.model), (view.epoch, expected))
            self.assertEqual(res.reused, size if prefix else 0)
            self.assertEqual(res.reused+sum(r.delivered for r in res.receipts), len(expected))
        return res

    def test_adjacent(self):
        res = self.check_choice(self.first, 55)
        self.assertEqual(len(res.receipts), 1)
        self.assertEqual(res.receipts[0].parts, 2)

    def test_gap_and_reuse(self):
        cold = self.check_choice(self.first, 110)
        warm = self.check_choice(self.first, 110, prefix=cold.model[:55])
        self.assertEqual([r.parts for r in cold.receipts], [1, 1])
        self.assertEqual([r.parts for r in warm.receipts], [1])
        self.assertEqual(warm.model, cold.model)

    def test_switch_inside_read_and_rollback(self):
        a = self.check_choice(self.first, 110, size=23, switch=True)
        b = self.check_choice(self.fixture.views.capture(), 110, size=23)
        again = self.check_choice(self.fixture.select(self.fixture.first), 110, size=23)
        self.assertEqual((a.epoch, b.epoch, again.epoch), (1, 2, 3))
        self.assertNotEqual(a.model, b.model)
        self.assertEqual(a.model, again.model)

    def test_shared_prefix_and_verified_windows(self):
        from catalog_view import CacheLimits, Catalogs

        f = self.fixture
        f.views = Catalogs(authorize=f.approved, max_parts=3,
                           cache=CacheLimits(payload_bytes=110, windows=20, catalogs=3))
        view = f.select(f.first)
        raw = f.plans[view.pin][2]
        approvals = {Selection(view.pin, 55, start, start+55,
                               sha256(raw[:55]+raw[start:start+55]).hexdigest())
                     for start in (55, 110)}
        reused = None
        calls = []
        for i, pos in enumerate((55, 110, 55)):
            choice, = [s for s in approvals if s.start == pos]
            pack = assemble(view, choice, approve=lambda e, s: e == 1 and s in approvals,
                            limit=110, pair=(0, 2), serial=i, chunk=5,
                            exchange=f.exchange, prefix=reused)
            self.assertEqual(pack.model, raw[:55]+raw[pos:pos+55])
            calls.append(sum(item.calls for item in pack.receipts))
            reused = pack.model[:55]
        self.assertGreater(calls[0], calls[1])
        self.assertGreater(calls[1], 0)
        self.assertEqual(calls[2], 0)
        self.assertEqual(f.views.cache_info()["payload_bytes"], 110)
        f.views.clear_cache(view.pin)
        self.assertEqual(f.views.cache_info()["payload_bytes"], 0)
    def test_sparse_readout_across_pages(self):
        import test_paged_catalog as paged

        f = paged.Pages()
        self.addCleanup(f.doCleanups)
        f.setUp()
        view = f.select(f.first)
        source = f.plans[view.pin][2]
        parent = bytes([212])*165
        goal = source[:55]+parent[55:110]+source[110:]
        choice = RowUpdate(view.pin, sha256(parent).hexdigest(), sha256(goal).hexdigest(),
                           55, ((0, 0), (2, 110)))

        def route(pin, page, part, requests):
            if not page.index and f.book.capture().pin == f.first:
                f.select(f.second)
            return f.exchange(pin, page, part, requests)

        for idx in range(2):
            res = update_rows(view, parent, choice, approve=lambda e, s: e == 1 and s == choice,
                              limit=165, pair=(1, 2), serial=idx, chunk=5,
                              fetch_page=f.load, exchange=route)
            self.assertEqual((res.epoch, res.reused, res.model), (1, 55, goal))
            self.assertEqual(sum(x.page_loads for x in res.receipts), 2 if not idx else 0)
            if idx:
                self.assertEqual(sum(x.calls for x in res.receipts), 0)
        self.assertEqual(f.loads, [(view.pin, 0), (view.pin, 2)])
        self.assertEqual(f.book.capture().epoch, 2)

    def test_full_prefix_on_pages(self):
        import test_paged_catalog as paged

        f = paged.Pages()
        self.addCleanup(f.doCleanups)
        f.setUp()
        view = f.select(f.first)
        data = f.plans[view.pin][2]
        target = data[:55]+data[110:]
        choice = Selection(view.pin, 55, 110, 165, sha256(target).hexdigest())
        res = assemble(view, choice, approve=lambda e, s: e == 1 and s == choice,
                       limit=110, pair=(0, 2), serial=8, chunk=5,
                       fetch_page=f.load, exchange=f.exchange)
        self.assertEqual((res.model, res.reused), (target, 0))
        self.assertEqual(f.loads, [(view.pin, 0), (view.pin, 2)])

    def test_flat_rows(self):
        f = self.fixture
        view = self.first
        data = f.plans[view.pin][2]
        before = data[:110]
        after = data[55:110]+before[55:]
        change = RowUpdate(view.pin, sha256(before).hexdigest(), sha256(after).hexdigest(),
                           55, ((0, 55),))
        for gap in range(3):
            res = update_rows(view, before, change, approve=lambda e, s: e == 1 and s == change,
                              limit=110, pair=(i for i in range(3) if i != gap),
                              serial=gap, chunk=5, exchange=f.exchange)
            self.assertEqual((res.model, res.reused), (after, 55))
            self.assertEqual(sum(q.verified for q in res.receipts), 55)

if __name__ == "__main__":
    unittest.main()

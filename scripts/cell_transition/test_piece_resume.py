"""Synthetic positive examples for the positional resume planner."""
import importlib.util
from pathlib import Path
import unittest


def module():
    spec = importlib.util.spec_from_file_location(
        "piece_resume", Path(__file__).with_name("piece_resume.py"))
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


r = module()


def version(n, last):
    return dict(kind="version", manifest="example", payload="data", pin="approved",
                sizes=[r.WIDTH] * (n - 1) + [last], info_bytes=151,
                leaves=[str(i) for i in range(n)])


class TestResume(unittest.TestCase):
    def test_short_tail_and_export(self):
        h = version(4, 1)
        a = r.plan(h, [0, 2])
        self.assertEqual(a.queues, ((3,), (1,), ()))
        self.assertEqual(a.wire, (312, 17071, 24, 2))
        b = r.plan(h, [2, 3, 0])
        self.assertEqual(r.reconcile(a, [3], b), 1)
        c = r.plan(h, range(4))
        self.assertEqual(r.reconcile(b, [1], c), r.WIDTH)
        self.assertEqual(c.state, "check_export")
        self.assertEqual(c.wire, (0, 0, 0, 0))
        row = dict(kind="export", version=2, sha256="data", bytes=49153,
                   manifest="example", verified=True)
        d = r.plan(h, range(4), number=2, export=row)
        self.assertEqual(r.reconcile(c, [], d), 0)
        self.assertEqual(d.state, "exported")

    def test_all_position_sets(self):
        for n in range(3, 12):
            h = version(n, r.WIDTH)
            for mask in range(1 << n):
                seen = [i for i in range(n) if mask >> i & 1]
                missing = sorted(set(range(n)) - set(seen))
                p = r.plan(h, seen)
                offered = [i for step in p.batches for i in step]
                self.assertEqual(sorted(offered), missing)
                for k in range(3):
                    self.assertEqual([i for i in offered if i % 3 == k],
                                     [i for i in missing if i % 3 == k])
                for step in p.batches:
                    self.assertEqual(len({i % 3 for i in step}), len(step))
                    self.assertLessEqual(sum(h["sizes"][i] for i in step), r.LIMIT)
                self.assertEqual(len(p.batches), max(max(map(len, p.queues)),
                                                     (len(missing) + 1) // 2))


if __name__ == "__main__":
    unittest.main()

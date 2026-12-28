"""Exhaustively compare the two models with independent finite coverings."""
from itertools import combinations, product
import unittest
if __package__:
    from .lookup_window import online, partition
else:
    from lookup_window import online, partition


def groups(rows, costs, lifetime):
    n = len(rows)
    for mask in range(1 << (n-1)):
        cut = [0]+[i for i in range(1, n) if mask & (1 << (i-1))]+[n]
        if max(b-a for a,b in zip(cut, cut[1:])) <= lifetime:
            yield sum(sum(costs[k] for k in set().union(*rows[a:b]))
                      for a,b in zip(cut, cut[1:]))


def cover(points, lifetime):
    if not points:
        return 0
    # Allow even unnecessary prefetches at unused positions.
    for count in range(1, len(points)+1):
        for anchors in combinations(range(max(points)+1), count):
            if all(any(a <= p < a+lifetime for a in anchors) for p in points):
                return count
    raise AssertionError()


class LookupWindowTests(unittest.TestCase):
    def test_unobserved(self):
        self.assertEqual(online([], {}, 9).keys, 0)
        self.assertEqual(partition([], {}, 9)[0], ())

    def test_independent_coverage(self):
        for n in range(1, 10):
            for pattern in product((0, 1), repeat=n):
                rows = [{'x'} if p else set() for p in pattern]
                points = [i for i,p in enumerate(pattern) if p]
                for width in range(1, n+1):
                    self.assertEqual(online(rows, {'x':2}, width).keys, cover(points, width))

    def test_group_optimum(self):
        prices = {'x':1319, 'y':1899}
        copies = {'x':1, 'y':2}
        for n in range(1, 6):
            for rows in product((set(), {'x'}, {'y'}, {'x','y'}), repeat=n):
                for width in range(1, n+1):
                    prior = online(rows, copies, width, aligned=True)
                    independent = online(rows, copies, width)
                    cuts, opt = partition(rows, copies, width)
                    self.assertEqual(opt.application_bytes, min(groups(rows, prices, width)))
                    self.assertLessEqual(independent.application_bytes, opt.application_bytes)
                    self.assertLessEqual(opt.application_bytes, prior.application_bytes)
                    self.assertEqual(cuts[0], 0)

    def test_shared_content(self):
        rows = [{'p','q','r', k} for k in 'abcdedafa']
        copies = {k:2 for row in rows for k in row}
        for width, answers in [(2,(24,24,24)), (3,(16,16,16)), (4,(18,16,16)),
                               (5,(14,14,13)), (9,(9,9,9))]:
            _, plan = partition(rows, copies, width)
            models = [online(rows, copies, width, aligned=True), plan, online(rows, copies, width)]
            self.assertEqual(tuple(m.keys for m in models), answers)
            for m in models:
                self.assertEqual(m.announcements, 2*m.keys)
                self.assertEqual(m.calls, 10*m.keys)
                self.assertEqual(m.application_bytes, 1899*m.keys)

    def test_variable_copies(self):
        rows = [{'x','y'},{'x','z'},{'x','y'}]
        plan = online(rows, {'x':2, 'y':1, 'z':2}, 3)
        self.assertEqual(plan.events, ({'x','y'},{'z'},set()))
        self.assertEqual((plan.keys,plan.announcements,plan.calls), (3,5,27))
        self.assertEqual(plan.application_bytes, 5117)


if __name__=="__main__":
    unittest.main()

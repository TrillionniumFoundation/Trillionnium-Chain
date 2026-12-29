from itertools import combinations_with_replacement, product
import unittest

from brackets import Publications


class BracketTests(unittest.TestCase):
    def test_against_every_interior_release(self):
        end = 4
        for c1, c2 in combinations_with_replacement(range(1, end + 2), 2):
            # A cut just after the horizon denotes an unobserved floor.
            views = [(0, 0)] + [(t, int(t >= c1) + int(t >= c2))
                                for t in sorted({c1, c2}) if t <= end]
            for a, b, c, d in combinations_with_replacement(range(end + 1), 4):
                # Ordered upper and lower endpoints with possibly overlapping windows.
                windows = [(a, c, 1), (b, d, 2)]
                study = Publications(views, windows, end)
                frontier = list(study.frontier())
                ordered = [(p, q) for p, q in product(range(a, c + 1), range(b, d + 1))
                           if p <= q]
                for g in range(end + 2):
                    low = study.bounds(g)
                    self.assertEqual(low, [v for t, v in frontier if t <= g][-1])
                    def score(t):
                        return int(t >= c1) + int(t >= c2)
                    def ok(x, y, e):
                        return all(score(t) >= int(x + g <= t) + int(y + g <= t)
                                   for t in range(e, end + 1))
                    starts = [next((e for e in range(end + 1) if ok(x, y, e)), end + 1)
                              for x, y in ordered]
                    lift = lambda x: end + 1 if x is None else x
                    self.assertEqual((min(starts), max(starts)),
                                     (lift(low.earliest), lift(low.latest)))
                    for start in range(end + 1):
                        first, last = study.required_grace(start)
                        self.assertEqual(first <= g, min(starts) <= start)
                        self.assertEqual(last <= g, max(starts) <= start)

    def test_censoring_retained(self):
        r = Publications([(2, 0), (5, 2)], [(0, 1, 2), (3, 4, 3)], 5)
        self.assertEqual(r.required_grace(5), (2, 3))
        at_two = r.bounds(2)
        self.assertEqual((at_two.earliest, at_two.latest), (5, None))
        self.assertEqual((at_two.censored_min, at_two.censored_max), (0, 1))
        self.assertEqual((at_two.missed_min, at_two.missed_max), (1, 2))
        self.assertEqual(r.bounds(3).censored_min, 1)

    def test_empty_roster(self):
        plan = Publications([(2, 0)], [], 2)
        self.assertEqual(plan.required_grace(2), (0, 0))
        self.assertEqual(plan.bounds(0).latest, 2)

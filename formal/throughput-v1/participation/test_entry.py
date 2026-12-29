"""Finite positive arithmetic checks with an independent all-cuts oracle."""
from itertools import combinations_with_replacement
import unittest
from entry import Ready, critical_graces, entry, minimum_grace, excluded_range


def exhaustive(views, barriers, grace, end):
    def good_at(t):
        retained = max(score for arrived, score in views if arrived <= t)
        return all(retained >= floor for release, floor in barriers if release + grace <= t)

    valid = [good_at(t) for t in range(views[0][0], end + 1)]
    return next((views[0][0]+i for i in range(len(valid)) if all(valid[i:])), None)


class Finite(unittest.TestCase):
    def test_enumeration(self):
        end, scenarios = 4, 0
        for start in range(end+1):
            for scores in combinations_with_replacement(range(4), end+1-start):
                views = list(zip(range(start, end+1), scores))
                for releases in combinations_with_replacement(range(end+1), 3):
                    barriers = list(zip(releases, (1, 2, 3)))
                    lower = [minimum_grace(views, barriers, t, end) for t in range(start, end+1)]
                    cuts = critical_graces(views, barriers, end)
                    previous = None
                    for grace in range(end + 2):
                        scenarios += 1
                        expected = exhaustive(views, barriers, grace, end)
                        result = entry(views, barriers, grace, end)
                        self.assertEqual(result.earliest, expected)
                        for t, needed in enumerate(lower, start):
                            self.assertEqual(grace >= needed, expected is not None and expected <= t)
                        if grace not in cuts:
                            self.assertEqual(result, previous)
                        previous = result
        self.assertEqual(scenarios, 125 * 35 * 6)

    def test_original_deadline_and_reentry(self):
        views = [(10, 14), (20, 48), (30, 62)]
        targets = [(0, 14), (5, 48), (7, 62)]
        self.assertEqual(entry(views, targets, 14, 30).earliest, 30)
        self.assertEqual(entry(views, targets, 23, 30).earliest, 10)
        self.assertEqual(minimum_grace(views, targets, 10, 30), 23)
        self.assertEqual(entry(views, targets, 24, 30).censored, (2,))

    def test_entry_debt_interval(self):
        # Each distinct completed output is supplied once for one generation.
        rows = [Ready(str(b), b, 8, b+1) for b in range(9)]
        for first in range(9):
            for last in range(first, 9):
                actual = [sum(t.weight for t in rows if t.bound < e)
                          for e in range(first, last+1)]
                self.assertEqual(excluded_range(rows, 2, 8, first, last),
                                 (min(actual), max(actual)))

    def test_retained_prefix_is_not_a_fresh_output(self):
        result = entry([(30, 62), (60, 62)], [(1, 14), (2, 48), (3, 62)], 0, 60)
        self.assertEqual(result.earliest, 30)
        self.assertEqual(result.after_deadline, (0, 1, 2))
        self.assertEqual(result.completion, (30, 30, 30))

    def test_only_visible_completions(self):
        result = entry([(5, 14), (7, 48)], [(2, 14), (3, 62)], 3, 7)
        self.assertEqual(result.outstanding, (1,))
        self.assertIsNone(result.earliest)
        self.assertEqual(result.censored, ())
        self.assertEqual(minimum_grace([(5, 14), (7, 48)], [(2, 14), (3, 62)], 7, 7), 5)


if __name__ == "__main__":
    unittest.main()

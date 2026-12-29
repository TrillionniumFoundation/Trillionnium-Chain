from fractions import Fraction as Q
from itertools import permutations
from random import Random
import unittest

from score_moments import ScoreBatch


def explicit(rows, axis, eta):
    total = sum(Q(row[0]) for row in rows)
    answer = Q(0)
    for i, (w, grad, score) in enumerate(rows):
        other = sum(Q(row[0]) for j, row in enumerate(rows) if j != i)
        baseline = other/(len(rows)-1)
        answer += Q(w)*Q(grad[axis]) + (Q(w)-baseline)*Q(score[axis])/eta
    return answer/total


class ScoreTests(unittest.TestCase):
    def batch(self, sizes, eta=Q(3, 2)):
        return ScoreBatch(b"s"*32, sizes, 2, 5, 8, eta)

    def test_nonuniform_reduction(self):
        rows = [(1, [1, 2], [3, -1]), (4, [2, 1], [0, 4]),
                (3, [1, -4], [-3, 2]), (5, [0, 2], [2, 1])]
        expected = tuple(explicit(rows, j, Q(3, 2)) for j in range(2))
        for sizes in ((4,), (1, 3), (2, 1, 1), (1, 1, 1, 1)):
            for order in permutations(range(len(sizes))):
                batch = self.batch(sizes)
                for k in order:
                    start = sum(sizes[:k])
                    data = batch.summarize(k, rows[start:start+sizes[k]])
                    self.assertTrue(batch.add(data))
                    self.assertFalse(batch.add(data))
                    self.assertEqual(len(data), 152)
                self.assertEqual(batch.estimate(), expected)

    def test_rounding_and_singleton_slot(self):
        rng = Random(639913)
        for n in (2, 3, 7, 17):
            for _ in range(10):
                rows = [(rng.uniform(1, 5), [rng.uniform(-8, 8), 0],
                         [rng.uniform(-8, 8), 0]) for i in range(n)]
                batch = self.batch((n-1, 1))
                batch.add(batch.summarize(1, rows[-1:]))
                with self.assertRaises(ValueError):
                    batch.estimate()
                batch.add(batch.summarize(0, rows[:-1]))
                self.assertLessEqual(abs(batch.estimate()[0]-explicit(rows, 0, Q(3, 2))),
                                     batch.rounding_error)

    def test_constant_weight_cancels_score(self):
        batch = self.batch((2,))
        batch.add(batch.summarize(0, [(3, [1, 1], [2, 5]), (3, [3, -1], [7, 4])]))
        self.assertEqual(batch.estimate(), (Q(2), Q(0)))

    def test_context_includes_risk(self):
        first, second = self.batch((2,)), self.batch((2,), Q(1))
        data = first.summarize(0, [(3, [0, 1], [2, 2])]*2)
        with self.assertRaises(ValueError):
            second.add(data)
        with self.assertRaises(ValueError):
            self.batch((1,))


if __name__ == "__main__":
    unittest.main()

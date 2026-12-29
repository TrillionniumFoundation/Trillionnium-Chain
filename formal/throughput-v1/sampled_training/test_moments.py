from fractions import Fraction as Q
from itertools import permutations, product
import random
import unittest

from moments import Batch, Plan, SCALE, decode, summarize


def unit(n, *, axes=1, weight=3, bound=1):
    return Plan(b"x"*32, (1,)*n, axes, weight, bound)


def wire(plan, slot, *rows):
    return summarize(plan, slot, rows).encode()


class FixedBatch(unittest.TestCase):
    def test_sign_of_normalized_slots(self):
        plan = unit(2)
        self.assertEqual(Q(-1, 4), (Q(-1) + Q(1, 2))/2)
        batch = Batch(plan)
        self.assertEqual(batch.bounds(), ((-1, 1),))
        batch.add(wire(plan, 0, (1, [-1])))
        self.assertEqual(batch.bounds(), ((-1, Q(1, 2)),))
        with self.assertRaises(ValueError):
            batch.estimate()
        batch.add(wire(plan, 1, (3, [0.5])))
        self.assertEqual(batch.estimate(), (Q(1, 8),))
        self.assertEqual(batch.weighted_mean(), (Q(1, 4),))

    def test_exhaustive_missing_box(self):
        plan = unit(3)
        grid = list(product([1, 2, 3], [-1, 0, 1]))
        for w, x in grid:
            batch = Batch(plan)
            batch.add(wire(plan, 0, (w, [x])))
            truth = [Q(w*x + u*y + v*z, w+u+v)
                     for (u, y), (v, z) in product(grid, repeat=2)]
            self.assertEqual(batch.bounds(), ((min(truth), max(truth)),))

    def test_order_regrouping_and_partial_overlap(self):
        plan = Plan(b"x"*32, (2, 1, 1), 2, 4, 2)
        rows = [(2, [1, -1]), (4, [2, 1]), (1, [-1, 1]), (3, [-2, 0])]
        pieces = [wire(plan, 0, *rows[:2]), wire(plan, 1, rows[2]), wire(plan, 2, rows[3])]
        expected = (Q(3, 10), Q(3, 10))
        for a, b, c in permutations(pieces):
            x, y = Batch(plan), Batch(plan)
            self.assertTrue(x.add(a))
            self.assertFalse(x.add(a))
            x.add(b)
            y.add(b)
            y.add(c)
            self.assertEqual(x.merge(y).estimate(), expected)
            self.assertEqual(y.merge(x).estimate(), expected)
            self.assertGreater(x.missing, 0)

    def test_resolution_and_context_are_explicit(self):
        base, other = unit(1), Plan(b"z"*32, (1,), 1, 3, 1)
        batch = Batch(base)
        first = wire(base, 0, (1, [0]))
        self.assertEqual(decode(base, first).encode(), first)
        self.assertEqual(len(first), 72)
        with self.assertRaises(ValueError):
            batch.add(wire(other, 0, (1, [0])))
        self.assertEqual(batch.missing, 1)
        batch.add(first)
        with self.assertRaises(ValueError):
            batch.add(wire(base, 0, (2, [0])))
        with self.assertRaises(ValueError):
            batch.estimate()

    def test_quantized_bound_against_exact_input_arithmetic(self):
        rng = random.Random(281290)
        plan = Plan(b"x"*32, (13,), 1, 5, 44)
        for _ in range(32):
            rows = [(rng.uniform(1, 5), [rng.uniform(-44, 44)]) for _ in range(13)]
            truth = sum(Q(w)*Q(x[0]) for w, x in rows) / sum(Q(w) for w, x in rows)
            batch = Batch(plan)
            batch.add(wire(plan, 0, *rows))
            self.assertLessEqual(abs(truth-batch.estimate()[0]), plan.rounding_error)

    def test_unequal_groups_use_the_full_count(self):
        plan = Plan(b"x"*32, (1, 3), 1, 5, 6)
        batch = Batch(plan)
        batch.add(wire(plan, 1, *[(2, [1])]*3))
        with self.assertRaises(ValueError):
            batch.weighted_mean()
        batch.add(wire(plan, 0, (5, [-4])))
        self.assertEqual(batch.weighted_mean(), (Q(-14, 4),))
        self.assertEqual(batch.estimate(), (Q(-14, 11),))

    def test_integer_layout_extrema(self):
        plan = unit(1, axes=2, weight=2**18, bound=2**18)
        buf = wire(plan, 0, (2**18, [-2**18, 2**18]))
        self.assertEqual(len(buf), 88)
        self.assertEqual(decode(plan, buf).mass, 2**18*SCALE)
        batch = Batch(plan)
        batch.add(buf)
        self.assertEqual(batch.estimate(), (-2**18, 2**18))


if __name__ == "__main__":
    unittest.main()

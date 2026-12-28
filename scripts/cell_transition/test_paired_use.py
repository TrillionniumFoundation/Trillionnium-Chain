import unittest
from dataclasses import replace
from fractions import Fraction
from itertools import product

from cell_transition import Window
from paired_use import Outcome, Pair, Trial, exact_tail, measure
from test_cell_transition import fixture


class PairedUse(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        w = Window(5 * 32769)
        a = w.switch(0, *fixture())
        b = w.switch(1, *fixture(84, 3))
        pairs = tuple(Pair(str(i), "unit-" + str(i)) for i in range(8))
        cls.plan = Trial(a.pin, b, pairs, 5, 2 * 10**9)
        cls.rows = tuple(Outcome(p.task, a.pin, b.pin, b.revision, "paired_use",
                                 False, True, 3) for p in pairs)

    def test_exact_against_all_binary_signs(self):
        for n in range(13):
            outcomes = tuple(sum(p) for p in product((0, 1), repeat=n))
            for k in range(n + 1):
                self.assertEqual(exact_tail(k, n-k),
                                 Fraction(sum(x >= k for x in outcomes), 2**n))

    def test_synthetic_gain_and_cost(self):
        r = measure(self.plan, self.rows)
        self.assertEqual((r.planned, r.matched, r.paired_per_second), (8, 8, 4))
        self.assertEqual((r.p_adjusted, r.net_correct_per_cost), (Fraction(5, 256), Fraction(1, 3)))
        self.assertEqual(measure(self.plan, self.rows[::-1]), r)

    def test_missing_and_stopped_remain_in_denominator(self):
        for stop in ("deferred", "revoked", "timeout", "unavailable", "failed"):
            row = replace(self.rows[6], status=stop, parent_correct=None, candidate_correct=None)
            r = measure(self.plan, self.rows[:6] + (row,))
            self.assertEqual((r.matched, r.known_cost, r.missing), (6, 21, ("7",)))
            self.assertEqual(r.stops, (("6", stop),))
            self.assertEqual(r.delta_interval, (Fraction(1, 2), 1))
            self.assertIsNone(r.p_adjusted)
            self.assertIsNone(r.net_correct_per_cost)

    def test_every_completion_inside_bounds(self):
        for used in range(9):
            r = measure(self.plan, self.rows[:used])
            deltas = [(used+sum(s))/8 for s in product((-1, 0, 1), repeat=8-used)]
            self.assertEqual(r.delta_interval, (min(deltas), max(deltas)))

    def test_duplicate_cluster_task_or_unpaired(self):
        first = self.rows[0]
        for rows in ((first, first), (replace(first, task="other"),),
                     (replace(first, status="deferred"),), (replace(first, parent_correct=1),),
                     (replace(first, revision=3),), (replace(first, candidate_pin=b"x"*64),)):
            with self.assertRaises(ValueError):
                measure(self.plan, rows)
        with self.assertRaises(ValueError):
            measure(replace(self.plan, pairs=(Pair("a", "c"), Pair("b", "c"))), ())

    def test_parent_binds_actual_previous_local_view(self):
        wrong_parent = b"p" * 64
        coherent_rows = tuple(replace(r, parent=wrong_parent) for r in self.rows)
        with self.assertRaisesRegex(ValueError, "actual previous"):
            measure(replace(self.plan, parent=wrong_parent), coherent_rows)
        legacy = replace(self.plan.candidate, previous_pin=None)
        with self.assertRaisesRegex(ValueError, "actual previous"):
            measure(replace(self.plan, candidate=legacy), self.rows)

    def test_rollback_captures_immediate_predecessor(self):
        w = Window(5 * 32769)
        a = w.switch(0, *fixture())
        self.assertIsNone(a.previous_pin)
        b = w.switch(1, *fixture(84, 3))
        self.assertEqual(b.previous_pin, a.pin)
        restored = w.switch(2, *fixture())
        self.assertEqual((restored.pin, restored.previous_pin, restored.revision), (a.pin, b.pin, 3))
        plan = Trial(b.pin, restored, (Pair("task", "unit"),), 1, 1)
        self.assertEqual(measure(plan, ()).missing, ("task",))

    def test_ties_losses_and_unmeasured_efficiency(self):
        rows = tuple(replace(x, parent_correct=True, candidate_correct=False) for x in self.rows)
        self.assertEqual(measure(self.plan, rows).net_correct_per_cost, Fraction(-1, 3))
        ties = tuple(replace(x, parent_correct=True, cost_units=0) for x in self.rows)
        r = measure(self.plan, ties)
        self.assertEqual((r.ties, r.p_adjusted, r.net_correct_per_cost), (8, 1, None))


if __name__ == "__main__":
    unittest.main()

"""Unit checks and finite cross-checks. Run with python3 -B test_schedule.py."""
from pathlib import Path
import json
import unittest

import schedule as s


class ObservationSchedule(unittest.TestCase):
    def test_public_inputs(self):
        s.check_inputs()

    def test_dense_counts(self):
        self.assertEqual([s.dense(64, w) for w in range(4)],
                         [(2464, 64), (1248, 32), (847, 22), (640, 16)])

    def test_online_two_extra_heights(self):
        counts = [1, 2, 4, 8] * 16
        offline = s.offline(counts, 2)
        online = s.online(counts, 2)
        self.assertEqual([b.height for b in offline], list(range(7, 71, 3)))
        self.assertEqual([b.height for b in online], list(range(9, 73, 3)))
        self.assertEqual(s.score(offline, counts, 2), (847, 22, 64, 233))
        self.assertEqual(s.score(online, counts, 2), (891, 22, 64, 245))

    def test_online_three_extra_heights(self):
        counts = [1, 2, 4, 8] * 16
        policy = s.online(counts, 3)
        self.assertEqual(s.score(policy, counts, 3), (640, 16, 64, 176))
        self.assertEqual(s.describe(policy, counts, 3)["mean_logical_s"], 67.333)
        self.assertEqual(s.describe(policy, counts, 3)["p95_logical_s"], 90)

    def test_full_blocks_flush_immediately(self):
        counts = [256] * 64
        self.assertEqual(s.score(s.online(counts, 3), counts, 3), (2464, 64, 64, 0))

    def test_split_body_cost(self):
        counts = [2, 1]
        self.assertEqual(s.score(s.offline(counts, 1, 2), counts, 1, 2), (15, 2, 3, 1))
        self.assertEqual(s.unrestricted(counts, 1, 2), (15, 2, 2, 0))

    def test_empty_release_gaps(self):
        counts = [0, 1, 0, 0, 2]
        self.assertEqual(s.score(s.offline(counts, 1), counts, 1), (19, 2, 2, 0))
        self.assertEqual(s.score(s.online(counts, 1), counts, 1), (21, 2, 2, 3))
        self.assertEqual(s.minimum_batches([0, 0], 3), 0)

    def test_finite_supply_uses_early_slots(self):
        self.assertTrue(s.feasible([1], [1, 0], 1))
        self.assertTrue(s.earliest_deadline([1], [1, 0], 1))
        self.assertEqual(s.online([1], 1)[0].height, 8)
        self.assertFalse(s.feasible([1], [0, 0], 1))

    def test_interval_matters_even_with_enough_total_capacity(self):
        self.assertFalse(s.feasible([0, 2], [2, 0, 1], 1, 1))
        self.assertFalse(s.assignment([0, 2], [2, 0, 1], 1, 1))
        self.assertTrue(s.feasible([0, 2], [1, 1, 1], 1, 1))

    def test_constant_service_and_tail(self):
        self.assertEqual([s.minimum_batches([1024], w) for w in range(4)], [4, 2, 2, 1])
        self.assertEqual([s.minimum_batches([512] * 4, w) for w in range(4)], [2, 2, 2, 2])
        self.assertFalse(s.feasible([512] * 4, [1] * 7, 3))
        self.assertTrue(s.earliest_deadline([512] * 4, [2] * 7, 3))

    def test_input_scope(self):
        for counts, w, cap in [([], 1, 1), ([True], 0, 1), ([1], True, 1),
                               ([-1], 1, 1), ([2], 1, 257), ([1], -1, 1)]:
            with self.assertRaises(ValueError):
                s.online(counts, w, cap)
        with self.assertRaises(ValueError):
            s.feasible([1], [1], 1)

    def test_plan_coverage_deadline_and_batch_capacity(self):
        for plan in [[], [s.Batch(8, (7,))], [s.Batch(7, (7, 7))]]:
            with self.assertRaises(ValueError):
                s.score(plan, [2], 1, 1)
        with self.assertRaises(ValueError):
            s.score([s.Batch(9, (7,))], [1], 1)

    def test_full_finite_recomputation(self):
        r = s.record()
        self.assertEqual(r["dense_enumeration"],
                         dict(cases=56, candidate_sets=65532, feasible_sets=19983))
        self.assertEqual(r["capacity_enumeration"],
                         dict(cases=1280, online_exact_links=816,
                              online_tight_positive=195, offline_more_bodies_than_tiebreak=134))
        self.assertEqual(r["supply_enumeration"],
                         dict(cases=56160, feasible=49035, infeasible=7125))
        for flag in ("native_execution", "production_qualification", "wall_time_certified"):
            self.assertIs(r[flag], False)
        expected = Path(__file__).with_name("record.json")
        self.assertEqual(expected.read_text(), json.dumps(r, sort_keys=True, indent=2) + "\n")


if __name__ == "__main__":
    unittest.main()

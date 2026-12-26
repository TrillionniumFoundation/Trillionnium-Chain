"""Compare assignment witnesses with a separate, exhaustive small oracle."""
import itertools
import unittest

from release_capacity import experiment, minimum_ticks


def brute(masks, durations):
    choices = [[i for i in range(len(durations)) if mask & (1 << i)] for mask in masks]
    return min((max(owners.count(i) * d for i, d in enumerate(durations))
                for owners in itertools.product(*choices)), default=None)


class CapacityTests(unittest.TestCase):
    def check_plan(self, masks, durations):
        plan = minimum_ticks(masks, durations)
        self.assertEqual(plan.ticks, brute(masks, durations))
        if not plan.ticks:
            self.assertEqual(plan.assignment, ())
            self.assertEqual(plan.unavailable, tuple(i for i, mask in enumerate(masks) if mask == 0))
            return
        self.assertEqual(len(plan.assignment), len(masks))
        for mask, owner in zip(masks, plan.assignment):
            self.assertTrue(mask & (1 << owner))
        for peer, d in enumerate(durations):
            self.assertLessEqual(plan.assignment.count(peer) * d, plan.ticks)
        cut = plan.limiting_mask
        self.assertEqual(plan.previous_slots, sum((plan.ticks - 1) // d
                         for i, d in enumerate(durations) if cut & (1 << i)))
        self.assertEqual(plan.required_slots, sum(not (m & ~cut) for m in masks))
        self.assertGreater(plan.required_slots, plan.previous_slots)

    def test_exact_optimum_and_cut(self):
        for durations in ((1, 1, 1), (2, 3, 7), (8, 2, 1)):
            for masks in itertools.product(range(8), repeat=4):
                self.check_plan(masks, durations)

    def test_shared_bottleneck(self):
        plan = minimum_ticks((1, 1, 1, 7), (4, 1, 1))
        self.assertEqual(plan.ticks, 12)
        self.assertEqual(plan.limiting_mask, 1)

    def test_reassign_and_empty(self):
        self.check_plan((3, 5, 5), (1, 1, 1))
        self.check_plan((), (1,))
        self.check_plan((1, 0, 1, 0), (1,))

    def test_invalid(self):
        for masks, durations in [((True,), (1,)), ((2,), (1,)), ((-1,), (1,)),
                                 ((), ()), ((), (1,) * 13), ((1,) * 4097, (1,)),
                                 ((), (0,)), ((), (True,)), ((), (2**31,))]:
            with self.assertRaises(ValueError):
                minimum_ticks(masks, durations)

    def test_profile_endpoint(self):
        plan = minimum_ticks((4095,) * 4096, (1,) * 12)
        self.assertEqual(plan.ticks, 342)
        self.assertEqual(len(plan.assignment), 4096)

    def test_pinned_geometry_simulation_only(self):
        report = experiment()
        self.assertIsNone(report["measured_network_rate"])
        self.assertFalse(report["production_activation"])
        self.assertEqual(report["qualification"], "HOLD_NO_GO")
        self.assertEqual(report["geometry"]["payload_bytes"], 272190131)
        rows = report["observations"]
        self.assertEqual(len(rows), 24)
        for row in rows:
            self.assertEqual(sum(row["assigned_per_peer"]), row["requested_slots"])
        self.assertEqual([r["ticks"] for r in rows if r["cache"] == "empty"],
                         [19500, 33750, 45000, 19500, 9000, 10000, 17000, 19500])
        for r in rows:
            if r["cache"] == "base-verified":
                self.assertEqual((r["requested_slots"], r["payload_bytes"]), (3, 1011315))


if __name__ == "__main__":
    unittest.main()

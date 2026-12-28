import itertools
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from service_windows import budget, simulate, summarize


class Windows(unittest.TestCase):
    def test_small_ordered_traces(self):
        for jobs in itertools.product(((0, 1), (2, 2), (3, 5), (4, 9)), repeat=3):
            for j in (0, 1):
                for cyclic in (False, True):
                    d = 5
                    gap = budget(jobs, d, j, cyclic)["minimum_gap"]
                    for g in (gap, gap - 1):
                        if g < 2 * j:
                            continue
                        trace = jobs * (2 if cyclic else 1)
                        ok = True
                        for shifts in itertools.product(set((-j, j)), repeat=len(trace)):
                            arrivals = [i * g + a for i, a in enumerate(shifts)]
                            result = simulate(trace, arrivals, d)
                            if result["on_time"] != len(trace):
                                ok = False
                                break
                        if cyclic and g * len(jobs) < sum(b for _, b in jobs):
                            ok = False
                        self.assertEqual(ok, g == gap, (jobs, j, cyclic, g))

    def test_integer_boundary_and_idle_slot(self):
        jobs = [(3, 7), (4, 4)]
        self.assertEqual(budget(jobs, 5)["minimum_gap"], 7)
        self.assertEqual(simulate(jobs, [0, 6], 5)["latencies"], [3, 5])
        self.assertEqual(simulate(jobs, [0, 7], 5)["latencies"], [3, 4])

    def test_clock_scopes(self):
        data = summarize([[0, 2, 6, 9]], 5, 0)
        self.assertIsNone(data["process_to_exit"]["finite"]["minimum_gap"])
        self.assertEqual(data["epoch_only"]["periodic"]["minimum_gap"], 4)
        self.assertEqual(data["epoch_to_exit"]["periodic"]["minimum_gap"], 7)

    def test_full_period_jitter(self):
        self.assertEqual(budget([(4, 7)], 5, 1, True)["minimum_gap"], 9)

    def test_cross_cycle_wait(self):
        jobs = [(4, 4), (1, 1), (1, 9)]
        self.assertEqual(budget(jobs, 5, 1)["minimum_gap"], 3)
        self.assertEqual(budget(jobs, 5, 1, True)["minimum_gap"], 11)


if __name__ == "__main__":
    unittest.main()

"""Small, exact tests of the stated conditional arithmetic, with synthetic inputs only."""
from itertools import product
import json
from pathlib import Path
import unittest

from confirmation_delay import clock_floor, estimate, progress_tick, receiver_ticks


class ConfirmationDelayTests(unittest.TestCase):
    def setUp(self):
        self.plan = json.loads(Path(__file__).with_name("example.json").read_bytes())

    def test_example(self):
        self.assertEqual(estimate(self.plan), {
            "joint_progress_tick": 4, "receiver_ticks": [11, 13],
            "conditional_delay_ticks": 19, "unmet_or_unknown": []
        })

    def test_review_is_charged(self):
        self.plan["receivers"][1]["review"] += 7
        self.assertEqual(estimate(self.plan)["conditional_delay_ticks"], 26)

    def test_two_successor_conditions(self):
        self.assertIsNone(progress_tick([0, 6], [0, 12], 3))
        self.assertIsNone(progress_tick([0, 5], [0, 20], 3))
        self.assertEqual(progress_tick([0, 6], [0, 18], 3), 1)

    def test_whole_ancestry_and_equality(self):
        for times in product((239, 240, 241), repeat=7):
            floor = clock_floor(times)
            self.assertTrue(all(t <= floor + 120 for t in times))
            self.assertTrue(any(t > floor - 1 + 120 for t in times))
        self.assertEqual(clock_floor([12, 11]), 0)

    def test_unresolved_obligations(self):
        self.plan["include"] = None
        self.plan["premises"]["common_time_basis"] = False
        self.plan["successor_work_lower"] = None
        self.plan["receivers"][1]["review"] = None
        result = estimate(self.plan)
        self.assertIsNone(result["conditional_delay_ticks"])
        self.assertEqual(result["unmet_or_unknown"], [
            "common_time_basis", "include", "joint_progress_within_horizon", "receiver[1]"
        ])

    def test_input_contract(self):
        for invalid in (True, -1, 0.5):
            self.plan["receivers"][0]["poll"] = invalid
            with self.assertRaises(ValueError):
                estimate(self.plan)
        with self.assertRaises(ValueError):
            progress_tick([0, 6, 5], [0, 18, 19], 3)
        with self.assertRaises(ValueError):
            clock_floor([])

    def test_explicit_successor_sequences(self):
        # Exhaustive arithmetic inputs, independent of block construction or target changes.
        for weight in (2, 3, 4):
            for increments in product((2, 4), repeat=9):
                counts = list(range(len(increments) + 1))
                sums = [sum(increments[:i]) for i in counts]
                expected = next((i for i in counts if i >= 6 and sums[i] >= 6 * weight), None)
                self.assertEqual(progress_tick(counts, sums, weight), expected)

    def test_joint_clock_service_and_poll_phases(self):
        # Actual first eligible query starts at the next tick of a periodic poll.
        # The phase can differ by receiver. Other service terms take their full allowance.
        for first, second in product(range(2), range(4)):
            for wait_a, wait_b in product(range(8), repeat=2):
                finishes = []
                for i, (phase, wait) in enumerate(((first, wait_a), (second, wait_b))):
                    receiver = self.plan["receivers"][i]
                    receiver["clock_wait"] = wait
                    activation = max(receiver["prepare"], wait) + receiver["install"]
                    poll = (phase - activation) % (receiver["poll"] + 1)
                    finish = activation + poll + receiver["rpc"] + receiver["review"]
                    self.assertLessEqual(finish, receiver_ticks(receiver))
                    finishes.append(finish)
                self.assertLessEqual(2 + 4 + max(finishes),
                                     estimate(self.plan)["conditional_delay_ticks"])


if __name__ == "__main__":
    unittest.main()

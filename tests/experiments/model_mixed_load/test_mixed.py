"""Read back two retained releases, workload counters and phase upper bounds."""
import unittest

import verify as v
from verify import phase


class Mixed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = v.HERE/"observations"
        cls.ref = v.original()
        cls.control = v.load_history(cls.folder, 0)

    def setUp(self):
        self.row = v.load_history(self.folder, 8)

    def reject(self, message):
        with self.assertRaisesRegex(ValueError, message):
            v.check(self.row, self.ref, self.control, 8)

    def test_reproduction(self):
        data = v.verify(self.folder)
        self.assertEqual(v.dump(data), (v.HERE/"summary.json").read_text())
        self.assertEqual(len(data["runs"]), 12)
        self.assertEqual(len(data["comparisons"]), 8)
        self.assertEqual(data["distinct_confirmed_releases"], 2)
        self.assertIsNone(data["useful_updates_per_second"])

    def test_reopened_models_and_occupancy(self):
        for n in (0, 1, 8):
            row = v.load_history(self.folder, n)
            out = v.check(row, self.ref, self.control, n)
            self.assertEqual(out["packet_bytes"], 9412968 + n*36582)
            self.assertEqual(out["empty"], 182 if not n else 0)
            self.assertEqual(out["fixed_proof_bytes"], 9345720)
            self.assertEqual(out["transfer_tail"], n*6)
            self.assertEqual(out["transfers_confirmed_at_190"], 176*n)
            self.assertEqual(out["between_confirmations_logical_s"], 1280)

    def test_fee_maturity(self):
        self.row["accounts"][20][0] += 299
        self.reject("delayed fees")

    def test_model_release_anchor(self):
        self.row["rounds"][1]["release_observations"][2][-1] = False
        self.reject("release confirmation")

    def test_model_closure(self):
        self.row["rounds"][0]["closure"][1][4] = self.row["tip"]
        self.reject("unchanged closed evaluation")

    def test_pending_tail(self):
        self.row["audit"][1] += 48
        self.reject("transfer observations")

    def test_transfer_multiplicity(self):
        self.row["transfers"][-1] = self.row["transfers"][0]
        self.reject("distinct transactions")

    def test_packet_size(self):
        self.row["blocks"][87][1] -= 201
        self.reject("packet bytes")

    def test_phase_screen(self):
        # Enumerate intake and unexpired placement pairs by direct predicates.
        for first in (True, False):
            valid = [(s,t) for s in range(128) for t in range(128)
                     if (s or not first) and s <= 15 and 56 <= t and t-s <= 64]
            self.assertEqual(phase.windows(first), valid)
        self.assertEqual(phase.inspect()["pair_combinations"], 67320)
        self.assertEqual((phase.bound(61), phase.bound(62), phase.bound(189),
                          phase.bound(190), phase.bound(318)), (0, 1, 1, 2, 3))

    def test_one_parent_upper_count(self):
        # For an optimistic successful candidate take the earliest eligible
        # publication in each round. There is no later intake in that round.
        current, history = None, []
        for h in range(1, 2049):
            if h % 128 <= 15:
                current = h
            if h % 128 >= 56 and current is not None and h-current <= 64:
                history.append(h)
                current = None
            self.assertEqual(phase.bound(h), sum(t+6 <= h for t in history))


if __name__ == "__main__":
    unittest.main()

import unittest

import numpy as np

from factor_train import SEED, base
from projection import fit
from readback import archive, chunks, inspect, summarize


class Storage(unittest.TestCase):
    def test_spectrum(self):
        q, r = np.linalg.qr(np.array([[2., 1.], [2., -1.], [0., 0.]]))
        y = np.array([[3., 1.], [3., -1.], [1., 2.]])
        a, b, optimum = fit(q, r, y, 1)
        # Residual outside the column space costs 5. Omitting the second
        # singular direction costs 2. Six scalar responses share that loss.
        self.assertAlmostEqual(optimum, 7/6)
        self.assertAlmostEqual(np.square(q@r@a@b-y).mean(), optimum)

    def test_roster(self):
        data = archive()
        data["rows"].pop()
        # The identity check must not accept a trial at a different position.
        data["rows"][0], data["rows"][1] = data["rows"][1], data["rows"][0]
        with self.assertRaisesRegex(ValueError, "trial identity"):
            summarize(data)
        data["rows"] = []
        with self.assertRaises(ValueError):
            summarize(data)

    def test_recomputed(self):
        w = base()
        old = set(chunks(w) + [bytes(16384)])
        row = archive()["rows"][0]
        for change in ({"train_minimum": 1.}, {"action": "no_update"}, {"factors": "AAAA"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                inspect({**row, **change}, SEED, "shift", w, old)

    def test_paired_archive(self):
        summary = summarize(archive())
        for key, action in (("stationary", "no_update"), ("shift", "adopt")):
            group = summary[key]
            self.assertEqual(group["actions"], {action: 16})
            self.assertEqual((group["factor_new_total"], group["merged_new_total"]), (16, 1024))
            self.assertEqual(group["test_gain_positive"], 0 if key == "stationary" else 16)


if __name__ == "__main__":
    unittest.main()

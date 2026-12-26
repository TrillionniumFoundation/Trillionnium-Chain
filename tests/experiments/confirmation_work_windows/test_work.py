import itertools
import json
import unittest

from verify import HERE, check, inspect, online, oracle


class TestEligibility(unittest.TestCase):
    def test_independent_small_histories(self):
        count = 0
        for length in range(8):
            for seq in itertools.product((1, 2, 5), repeat=length):
                for d, m in ((0, 0), (0, 2), (2, 0), (1, 2), (3, 3), (6, 6)):
                    n = len(seq)
                    want = [next((h for h in range(j+d, n+1)
                                  if sum(seq[j:h]) >= m*seq[j-1]), None) for j in range(1, n+1)]
                    self.assertEqual(online(iter(seq), n, d, m), want)
                    self.assertEqual(oracle(seq, n, d, m), want)
                    count += 1
        self.assertEqual(count, 19680)

    def test_short_observation_and_large_integers(self):
        self.assertEqual(online([5, 1, 1, 1, 1, 1, 1], 1), [None])
        self.assertEqual(online([2**430]*7, 1), [7])
        self.assertEqual(online([4, 2]+[2]*11, 2), [13, 8])

    def test_missing_and_non_integer(self):
        for args in (([], 1), ([1, 0], 1), ([2.0], 1), ([True], 1), ([1], 1, -1), ([1], False)):
            with self.assertRaises(ValueError):
                online(*args)

    def test_censoring_and_readback(self):
        data = json.loads((HERE/"observations/trial-2.json").read_bytes())
        info = inspect(data, "pulse")
        self.assertEqual(info["recorded"]["last_confirmation"], 75)
        self.assertEqual(info["counterfactual"]["fifo_delays"][0], [32, 5])
        for limit in range(64, 81):
            got = online([r[2] for r in data[:limit]], 64)
            want = [x if x <= limit else None for x in info["recorded"]["first_heights"]]
            self.assertEqual(got, want)
        data[8][-1].pop()
        with self.assertRaisesRegex(ValueError, "coverage"):
            inspect(data, "pulse")

    def test_all_native(self):
        data = check(HERE/"observations", True)
        self.assertEqual(json.dumps(data, indent=2, sort_keys=True)+"\n", (HERE/"summary.json").read_text())
        even, graded, pulse = (data["paths"][k]["recorded"] for k in ("even", "graded", "pulse"))
        self.assertEqual([len(r["short_at_six"]) for r in (even, graded, pulse)], [0, 6, 12])
        self.assertEqual([len(r["met_work_at_five"]) for r in (even, graded, pulse)], [0, 5, 10])


if __name__ == "__main__":
    unittest.main()

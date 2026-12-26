"""Small exhaustive guard identities and recorded acquisition checks."""
import itertools
import json
import unittest
import verify as v


class Times(unittest.TestCase):
    def test_threshold(self):
        for n in range(5):
            for stamps in itertools.product(range(5), repeat=n):
                for skew in range(5):
                    threshold = v.installed_prefix(stamps, skew)
                    for now in range(6):
                        self.assertEqual(now >= threshold, all(x <= now + skew for x in stamps))

    def test_peak(self):
        self.assertEqual(v.native()["tip_only_early_seconds"], [0,0,0,40,30,20,10,0])

    def test_direction(self):
        # A wall reading 2 ms past request with 4 ms of causal uncertainty.
        r = dict(first_wall_minus_request_ns=2*v.MS, elapsed_ms=4,
                 triples_ns=[[2*i, i, 2*i+1] for i in range(10)])
        self.assertEqual(v.interval(r), (-3*v.MS+9, 3*v.MS))
        shifted = {**r, "triples_ns":[[a-10,b+10,c-10] for a,b,c in r["triples_ns"]]}
        self.assertEqual(v.interval(r), v.interval(shifted))

    def test_children(self):
        data = v.clocks()
        self.assertEqual([r["children_within_parent"] for r in data["nodes"].values()], [9,9,0,9])
        self.assertIsNone(data["installed_skew_bound"])

    def test_recompute(self):
        self.assertEqual(v.report(), json.loads((v.D / "summary.json").read_bytes()))


if __name__ == "__main__":
    unittest.main()

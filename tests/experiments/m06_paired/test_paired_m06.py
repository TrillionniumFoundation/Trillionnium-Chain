import unittest
from copy import deepcopy
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import paired_m06 as paired


def run(digest):
    return ("binary", dict(original_stdout_sha256=digest, observed_records=84,
        recorded_warmup_records=12, cohorts=[
            dict(canonical_root=str(n), senders=n, paired_wall_ratio_median=0.5,
                 pairs=[dict(reference_wall_ns=4, candidate_wall_ns=2,
                             candidate_over_reference_wall_ratio=0.5) for _ in range(12)])
            for n in paired.block.SENDERS]))


class PairedTests(unittest.TestCase):
    def setUp(self):
        self.series = [run(str(i)) for i in range(5)]

    def test_whole_census(self):
        out = paired.summarize(self.series)
        self.assertEqual(out["observed_records"], 420)
        self.assertEqual(out["recorded_warmups"], 60)
        self.assertEqual([c["candidate_faster"] for c in out["cohorts"]], [60] * 3)
        self.assertIsNone(out["qualified_confirmed_tps"])
        self.assertFalse(out["production_activation"])

    def test_incomplete_duplicate_or_mixed(self):
        for last in ([], [self.series[0]], [("other", self.series[-1][1])]):
            with self.assertRaises(ValueError):
                paired.summarize(self.series[:-1] + last)

    def test_root_and_pairs(self):
        for field, value in (("canonical_root", "changed"), ("pairs", [])):
            rows = deepcopy(self.series)
            rows[0][1]["cohorts"][1][field] = value
            with self.assertRaises(ValueError):
                paired.summarize(rows)


if __name__ == "__main__":
    unittest.main()

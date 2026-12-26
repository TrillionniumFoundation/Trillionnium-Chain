import unittest
from copy import deepcopy

from compare_builds import HERE, compare, load, paired_adjusted, report


class Replication(unittest.TestCase):
    def test_non_timing_equality(self):
        result = report()
        self.assertEqual(result["distinct_candidates"], 32)
        self.assertEqual([r["pairs"] for r in result["runs"]], [128, 128])
        self.assertFalse(result["different_hosts"])

    def test_refuse_partial_or_changed(self):
        _, rows = load(HERE / "paired.jsonl")
        other = deepcopy(rows)
        key = (1, 3, "nodelay")
        other[key]["update"]["cached_chunks"] = 65
        with self.assertRaises(ValueError):
            compare(rows, other)
        del other[key]
        with self.assertRaises(ValueError):
            compare(rows, other)

    def test_common_slowdown_cancels(self):
        _, rows = load(HERE / "fresh13.jsonl")
        for (i, profile, arm), row in rows.items():
            for phase in ("cold", "update"):
                row[phase]["us"] = (3 if arm == "original" else 2) * (profile+1) * (i+1)
        for name, record in paired_adjusted(rows).items():
            for values in record.values():
                self.assertEqual(values, dict(median=1, minimum=1, above_one=0), name)
        for i in range(32):
            rows[i, 3, "original"]["cold"]["us"] *= 5
        self.assertEqual(paired_adjusted(rows)["persistent_rarest"]["cold"]["median"], 5)


if __name__ == "__main__":
    unittest.main()

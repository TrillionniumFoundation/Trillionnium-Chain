import json
import unittest

from latency import analyze, HERE, measure


def fixture():
    return [dict(posted_ns=10*h, observed_ns=10*h+6, packet_bytes=12)
            for h in range(1, 17)]


class LatencyTests(unittest.TestCase):
    def test_disjoint(self):
        result = measure(fixture(), 1)
        self.assertEqual(result["median_confirmation_ns"], 66)
        self.assertEqual(result["median_ack_ns"], 6)
        self.assertEqual(result["first_confirmation_ns"], 76)
        self.assertEqual(result["peak_pending_framed_bytes"], 16)
        self.assertEqual(result["outstanding_mean"], 96/166)

    def test_overlapping(self):
        rows = fixture()
        for row in rows:
            row["observed_ns"] += 30
        result = measure(rows, 4)
        self.assertEqual(result["outstanding_mean"], 36*16/196)
        self.assertEqual(result["peak_pending_framed_bytes"], 64)
        self.assertEqual(result["maximum_confirmation_ns"], 96)
        with self.assertRaises(ValueError):
            measure(rows, 1)

    def test_timestamp_tie(self):
        rows = fixture()
        rows[0]["observed_ns"] = 20
        self.assertEqual(measure(rows, 4)["peak_pending_framed_bytes"], 16)
        with self.assertRaises(ValueError):
            measure(rows, 1)

    def test_sequence(self):
        rows = fixture()
        with self.assertRaises(ValueError):
            measure(rows[:-1], 1)
        rows[1]["posted_ns"] = 27
        with self.assertRaises(ValueError):
            measure(rows, 1)

    def test_reference(self):
        self.assertEqual(analyze(), json.loads((HERE / "record.json").read_bytes()))


if __name__ == "__main__":
    unittest.main()

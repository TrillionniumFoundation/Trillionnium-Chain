"""Offline parser and scope tests. Mutations live only in local Python objects."""
import csv
import json
import unittest
from verify import ROOT, jsonl, originals, paced_run


class Original(unittest.TestCase):
    def setUp(self):
        self.rows = jsonl(ROOT / "unpaced-original.jsonl")

    def test_denominators(self):
        summary = originals(self.rows)
        self.assertEqual(summary["full_runs"], [7, 9])
        self.assertEqual([x['eligible_runs'] for x in summary['checkpoints']], [9, 6, 2])
        expected = [(0, 15), (16, 63), (16, 63), (64, 255), (64, 255),
                    (64, 255), (256, 256), (64, 255), (256, 256), (16, 63)]
        self.assertEqual([(row['success_min'], row['success_max'])
                          for row in summary['intervals']], expected)
        self.assertEqual(summary['conservative_log_only']['issued_calls_range'], [824, 1744])
        self.assertIsNone(summary['conservative_log_only']['busy_rpc_ns_directly_measured'])

    def test_removed_failure(self):
        with self.assertRaisesRegex(ValueError, "run count"):
            originals(self.rows[1:])

    def test_missing_middle_prefix(self):
        self.rows[6]["output"] = "\n".join(
            x for x in self.rows[6]["output"].splitlines() if '"completed_requests":64' not in x)
        with self.assertRaisesRegex(ValueError, "non-prefix"):
            originals(self.rows)

    def test_other_refusal(self):
        self.rows[0]["output"] = self.rows[0]["output"].replace("BUSY:Duplicate", "Other")
        with self.assertRaisesRegex(ValueError, "unknown stop"):
            originals(self.rows)


class Paced(unittest.TestCase):
    def setUp(self):
        base = ROOT / 'paced'
        self.calls = list(csv.DictReader((base / "calls-1.csv").read_text().splitlines()))
        self.events = jsonl(base / "events-1.jsonl")
        self.receipt = json.loads((base / "receipt-1.json").read_text())

    def check(self):
        return paced_run(self.calls, self.events, self.receipt, 1)

    def test_sum(self):
        summary, durations = self.check()
        self.assertEqual(summary["sum_call_ns"], sum(durations))
        self.assertEqual(summary["start_to_last_reply_ns"],
                         summary["sum_call_ns"] + summary["total_gap_ns"])

    def test_omitted_call(self):
        self.calls.pop(22)
        with self.assertRaisesRegex(ValueError, "count"):
            self.check()

    def test_gap(self):
        self.calls[1]["start_ns"] = self.calls[0]["start_ns"]
        with self.assertRaisesRegex(ValueError, "gap"):
            self.check()

    def test_nonce(self):
        self.calls[40]["after"] = self.calls[40]["before"]
        with self.assertRaisesRegex(ValueError, "nonce"):
            self.check()

    def test_counter(self):
        self.events[3]["metrics"]["busy_requests"] = 1
        with self.assertRaisesRegex(ValueError, "counters"):
            self.check()

    def test_retention(self):
        self.events[4]["retained_bodies"] = 15
        with self.assertRaisesRegex(ValueError, "reopen"):
            self.check()

    def test_p50(self):
        self.events[2]["upper_median_ns"] += 1
        with self.assertRaisesRegex(ValueError, "checkpoint"):
            self.check()


if __name__ == '__main__':
    unittest.main()

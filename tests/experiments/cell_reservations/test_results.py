import importlib.util
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("cohort_verify", HERE / "verify.py")
v = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(v)


class CohortTests(unittest.TestCase):
    def setUp(self):
        self.rows = [json.loads(line) for file in sorted((HERE / "observations").glob("part-*.jsonl"))
                     for line in file.read_text().splitlines()]

    def test_counts(self):
        data = v.collect(HERE / "observations")
        self.assertEqual(len(data), 12)
        for policy, count in (("reserved", 216), ("unreserved", 58)):
            selected = [r for r in data if r["policy"] == policy]
            self.assertEqual(sum(r["published"] for r in selected), count)
            self.assertEqual(sum(r["offers"] for r in selected), 288)

    def test_part(self):
        with self.assertRaisesRegex(ValueError, "count"):
            v.summarize(self.rows[:-1])

    def test_skipped_client(self):
        self.rows[1]["clients"][0]["id"] = 3
        with self.assertRaisesRegex(ValueError, "client set"):
            v.summarize(self.rows)

    def test_different_limit(self):
        self.rows[1]["budget"] += 1
        with self.assertRaisesRegex(ValueError, "resource"):
            v.summarize(self.rows)

    def test_accounting(self):
        self.rows[1]["sent"] += 1
        with self.assertRaisesRegex(ValueError, "exact ledger"):
            v.summarize(self.rows)

    def test_saved_chunks(self):
        self.rows[1]["clients"][0]["chunks"] = 15
        with self.assertRaisesRegex(ValueError, "success"):
            v.summarize(self.rows)


if __name__ == "__main__":
    unittest.main()

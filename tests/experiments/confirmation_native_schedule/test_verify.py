"""Recompute the recorded native schedule experiment and check the CSV contract."""
import json
import unittest

from run import HERE, digest, dump
from verify import check_items, expected, summarize, validate

DATA = HERE / "observations"


class NativeSchedule(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.total = summarize(DATA)
        cls.mixed = (DATA / "mixed/run-01.csv").read_bytes()
        cls.items = (DATA / "mixed/items.csv").read_bytes()

    def test_recompute(self):
        self.assertEqual((HERE / "summary.json").read_text(), dump(self.total))
        self.assertFalse(self.total["finality"])
        self.assertFalse(self.total["execution_authority"])
        self.assertFalse(self.total["production_activation"])

    def test_every_trial_restores_the_exact_stdout(self):
        for name, n in (("mixed", 12), ("uniform", 4)):
            group = DATA / name
            reports = json.loads((group / "receipts.json").read_text())["runs"]
            self.assertEqual(len(reports), n)
            for item in reports:
                raw = (group / f"run-{item['trial']:02}.csv").read_bytes()
                suffix = self.items if name == "mixed" else b""
                self.assertEqual(digest(raw + suffix), item["stdout_sha256"])

    def test_each_mixed_transaction(self):
        check_items(self.items)
        for r in self.total["mixed"].values():
            self.assertEqual(r["runs"], 6)
            self.assertEqual(r["packet_bytes"], 3612816)
            for name, q in r["schedules"].items():
                self.assertEqual(q["items"], 240)
                self.assertEqual(q["body_checks"], 64)
                self.assertEqual(q["confirmed"], 0 if name == "early" else 240)

    def test_rotation_and_reopens(self):
        r = validate(self.mixed, "legacy", 0)
        self.assertEqual(r["phases"]["reopens"], 5)
        with self.assertRaises(ValueError):
            validate(self.mixed, "legacy", 1)

    def test_window_and_branch_costs(self):
        for r in self.total["mixed"].values():
            s = r["schedules"]
            names = ("w0", "w1", "w2", "w3", "back2")
            self.assertEqual([s[k]["links"] for k in names], [2464, 1248, 891, 640, 847])
            self.assertEqual([s[k]["calls"] for k in names], [64, 32, 22, 16, 22])
            self.assertEqual([s[k]["p95_logical_s"] for k in names], [60, 70, 80, 90, 80])
            self.assertEqual([s[k]["mean_logical_s"] for k in names],
                             [60.0, 63.333, 70.208, 67.333, 69.708])

    def test_capacity_split(self):
        s = self.total["uniform_legacy"]["96"]["schedules"]
        self.assertEqual(s["w0"]["confirmed"], 6144)
        self.assertEqual(s["w3"]["confirmed"], 6144)
        self.assertEqual((s["w3"]["links"], s["w3"]["calls"], s["w3"]["body_checks"]),
                         (952, 24, 80))

    def test_full_requests(self):
        s = self.total["uniform_legacy"]["256"]["schedules"]
        self.assertEqual(s["w3"]["confirmed"], 16384)
        self.assertEqual(s["w3"]["calls"], 64)
        self.assertEqual(s["w3"]["links"], 2464)
        _, _, plans, seen = expected(256)
        self.assertEqual(plans["w0"], plans["w3"])
        self.assertEqual(seen["w0"], seen["w3"])

    def test_missing_item(self):
        with self.assertRaises(ValueError):
            check_items(self.items.split(b"\n", 1)[1])

    def test_wrong_observation_height(self):
        altered = self.items.replace(b",6,7,8,9,10,7\n", b",6,7,8,9,10,8\n", 1)
        self.assertNotEqual(self.items, altered)
        with self.assertRaises(ValueError):
            check_items(altered)

    def test_early_count(self):
        altered = self.mixed.replace(b"q,early,6,0,1,6,1,0,", b"q,early,6,0,1,6,1,1,", 1)
        self.assertNotEqual(self.mixed, altered)
        with self.assertRaises(ValueError):
            validate(altered, "legacy", 0)

    def test_incomplete_reopen(self):
        rows = [line for line in self.mixed.splitlines(True) if not line.startswith(b"r,16,")]
        with self.assertRaises(ValueError):
            validate(b"".join(rows), "legacy", 0)


if __name__ == "__main__":
    unittest.main()

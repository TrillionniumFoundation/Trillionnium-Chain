"""Independent API and trace checks. Unit tables are local and synthetic."""
from contextlib import closing
from itertools import product
import json
from pathlib import Path
import tempfile
import unittest

from coordinator import database, deliver, check_frontier, read_rows
from launch import inputs
from verify import PATTERNS, FIVE, compare, oracle, total, validate


class Recovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw, *_ = inputs()
        cls.results = validate(cls.raw)

    def test_observed_sweep(self):
        for k, v in self.results["each"].items():
            self.assertEqual(v["native_observations"],
                             [2560 if k=="R" else 5120, 2560 if k=="L" else 5120])
            self.assertEqual(v["journal_rereads"], 14080 if k in ("journal","sink") else 11520)
            self.assertEqual(v["sink_rereads"], 14080 if k=="sink" else 11520)
            self.assertEqual(v["retry_matches"], 2560 if k=="sink" else 0)
        self.assertEqual(len(self.results["prefixes"]), 11)

    def test_all_cumulative_trials(self):
        for uncut, cut in self.results["pairs"]:
            for row, counts in [(uncut, (0,0,0)), (cut, (5376,5120,256))]:
                self.assertEqual((row["journal_rereads"],row["sink_rereads"],row["retry_matches"]),
                                 counts)
                n = 2560 if row is uncut else 3584
                self.assertEqual(row["native_observations"], [n,n])

    def test_all_combinations_at_five_boundaries(self):
        # Finite schedule model, independent of the measured trials.
        checked = 0
        for pattern in product((None, *PATTERNS), repeat=5):
            stops = dict(zip(FIVE, pattern))
            previous = [0]*5
            for _, start, end, events in oracle(stops):
                self.assertEqual(start, previous)
                left, right, g, a, delivered = start
                for h, mask, applied, step, added, matched, ack in events:
                    self.assertEqual(h, a+1)
                    left += applied & 1
                    right += (applied & 2)//2
                    if step:
                        self.assertEqual((mask,left,right,g), (3,h,h,h-1))
                        g += 1
                    self.assertLessEqual(g, min(left,right))
                    if added or matched:
                        self.assertEqual((g, mask), (h,3))
                        self.assertEqual(added+matched,256)
                        self.assertEqual(delivered, total(h)-added)
                    delivered += added
                    a += ack
                    check_frontier([left,right],g,a)
                    self.assertIn(delivered,(total(a),total(g)))
                self.assertEqual(end, [left,right,g,a,delivered])
                previous = end
            self.assertEqual(previous, [16,16,16,16,2560])
            checked += 1
        self.assertEqual(checked, 7776)

    def test_sqlite_reopen(self):
        rows = [(f"unit-{i}", 7, i, f"body-{i}") for i in range(256)]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"unit.db"
            for expected in [(256,0), (0,256), (0,256)]:
                with closing(database(path, "delivered")) as db:
                    self.assertEqual(deliver(db,7,rows), expected)
                    self.assertEqual(read_rows(db, "delivered", 7), rows)

    def test_offline_record_accounting(self):
        for stage, field in [(0,3), (5,4), (5,5)]:
            trial = json.loads(self.raw.splitlines()[1])["trials"][1]
            trial["episodes"][stage]["events"][-1][field] += 1
            with self.assertRaises(ValueError):
                compare(trial, FIVE, {})

    def test_prefix_identity(self):
        trial = json.loads(self.raw.splitlines()[1])["trials"][1]
        trial["episodes"][-1]["start_body_sha256"] = "00"*32
        with self.assertRaises(ValueError):
            compare(trial, FIVE, {})


if __name__ == "__main__":
    unittest.main()

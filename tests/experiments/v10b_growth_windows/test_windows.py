"""Replay checks and a discrete oracle independent of the bound construction."""
import copy
from itertools import combinations, combinations_with_replacement
import json
import unittest

from intervals import Trace
from growth_windows import HERE, inputs, ledger, link, outputs
from lag_frontier import threshold, derive


def schedules(t, n, marks, d):
    # Literal hidden heights and report constraints only. No envelope inversion.
    for x in combinations_with_replacement(range(1, t+1), n):
        if all(0 <= p-x[h-1] and (h == n or d is None or p-x[h-1] <= d)
               for h, p in marks):
            yield x


def brute(test, t, weights, marks, d, observed=False):
    n = len(weights)
    if observed:
        placements = [[next(p for h, p in marks if h >= i) for i in range(1, n+1)]]
    else:
        placements = list(schedules(t, n, marks, d))
    test.assertTrue(placements)
    tr = Trace(t, weights, marks, d, observed=observed)
    worst = []
    for width in range(1, t+1):
        lows, highs = [], []
        for start in range(t-width+1):
            counts = [sum(w for w, point in zip(weights, x, strict=True)
                          if start < point <= start+width) for x in placements]
            low, high = min(counts), max(counts)
            test.assertEqual(tr.bounds(start, width), (low, high))
            lows.append(low)
            highs.append(high)
        worst.append(min(lows))
        test.assertEqual(tr.scan(width), [min(lows), lows.index(min(lows)), max(highs),
                                          highs.index(max(highs))])
    for k in range(1, sum(weights)+2):
        valid = next((i+1 for i, floor in enumerate(worst) if floor >= k), None)
        test.assertEqual(tr.guarantee(k), valid)
    return worst, len(placements)


class TestGrowth(unittest.TestCase):
    def test_exhaustive(self):
        models = placements = caps = 0
        for t in range(1, 5):
            for n in range(1, 5):
                for m in range(1, min(n, t)+1):
                    for heads in combinations(range(1, n), m-1):
                        for clocks in combinations(range(1, t+1), m):
                            marks = list(zip((*heads, n), clocks))
                            for weights in ([1]*n, [0, 2, 1, 3][:n], [3, 1, 0, 0][:n]):
                                tables = []
                                for d in [*range(t+1), None]:
                                    worst, num = brute(self, t, weights, marks, d)
                                    tables.append(worst)
                                    models += 1
                                    placements += num
                                brute(self, t, weights, marks, None, True)
                                for width in range(1, t+1):
                                    for k in range(1, sum(weights)+2):
                                        item = threshold(weights, marks, t, width, k)
                                        allowed = [j for j, seq in enumerate(tables) if seq[width-1] >= k]
                                        caps += 1
                                        if not allowed:
                                            self.assertEqual(item["status"], "impossible_even_if_immediate")
                                        elif allowed[-1] == len(tables)-1:
                                            self.assertEqual(item["status"], "no_cap_needed")
                                        else:
                                            self.assertEqual(item["max_lag_ns"], max(allowed))
        print(f"Exhausted {models} weighted lag cases, {placements} placements, {caps} lag thresholds")

    def test_published_tables(self):
        for key, data in outputs(None).items():
            self.assertEqual((HERE/key).read_bytes(), data.encode())
        self.assertEqual((HERE/"frontier.json").read_text(), derive())

    def test_identity(self):
        run, root, db = inputs()
        self.assertEqual(link(run, root, db)[1][-1], (257, 10855873985162))
        for k in ("native_root", "export_sha256", "native_tip", "db_sha256", "bytes"):
            with self.assertRaises(ValueError):
                link(run, root, {**db, k: None})

    def test_conservation(self):
        _, root, db = inputs()
        for ix in (1, 20, 21, 256, 257):
            for field in range(6):
                altered = copy.deepcopy(db)
                altered["rows"][ix][field] += 1
                with self.assertRaises(ValueError):
                    ledger(altered, root)
            altered = copy.deepcopy(db)
            altered["updates"][ix-1] -= 1
            with self.assertRaises(ValueError):
                ledger(altered, root)

    def test_boundary(self):
        summary = json.loads((HERE/"summary.json").read_bytes())
        tail = summary["markers"][-1]
        self.assertEqual([tail[k] for k in ("signed", "depth_screen", "account_keys", "other_keys")],
                         [1, 256, 2, 3])
        self.assertEqual(summary["totals"]["depth_screen"] + summary["depth_short"], 65533)
        for key in ["customer_submissions", "work_qualified", "observed_positive_receipts",
                    "external_payments", "training_updates"]:
            self.assertIsNone(summary[key])

    def test_invalid_inputs(self):
        for marks in [[], [(1, 7)], [(2, 4), (1, 5)], [(1, 4), (2, 4)], [(2, 9)]]:
            with self.assertRaises(ValueError):
                Trace(8, [1, 1], marks)
        with self.assertRaises(ValueError):
            Trace(8, [2, -1], [(2, 8)])


if __name__ == "__main__":
    unittest.main()

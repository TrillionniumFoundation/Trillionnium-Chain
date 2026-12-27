"""Exhaustive directly simulated turnover, spacing and finite-prefix completion."""
from itertools import combinations_with_replacement
import json
from pathlib import Path
import unittest
from cover import Cover, need


def oracle(ts, gap, kbits):
    seen = []
    for i, t in enumerate(ts):
        if kbits & (1 << i):
            continue
        if all(t - ts[j] > gap for j in seen):
            seen.append(i)
    return seen


class TestCover(unittest.TestCase):
    def test_complete_domains(self):
        instances = placements = checks = 0
        for n in range(8):
            for ticks in combinations_with_replacement(range(4), n):
                for span in range(4):
                    instances += 1
                    proof = Cover(ticks, span)
                    # Directly execute the original strict spacing test on every pattern.
                    values = [[] for _ in range(n+1)]
                    for mask in range(1 << n):
                        selected = oracle(ticks, span, mask)
                        values[mask.bit_count()].append(selected)
                        placements += 1
                    for k, all_counts in enumerate(values):
                        cert = proof.certificate(k)
                        mask = sum(1 << i for i in cert["carried"])
                        self.assertEqual(oracle(ticks, span, mask), cert["paced"])
                        self.assertEqual(min(map(len, all_counts)), proof.minimum(k))
                        self.assertEqual(sum(j-i for i,j in cert["groups"]),
                                         n-proof.cost[cert["minimum"]])
                    # The number mature by any given time ignores later ready work.
                    for t in range(-1, 4):
                        due = [x for x in ticks if x <= t]
                        cut = Cover(due, span)
                        for k, all_counts in enumerate(values):
                            worst = min(sum(ticks[i] <= t for i in row) for row in all_counts)
                            self.assertEqual(cut.minimum(k), worst)
                            checks += 1
        print(f"{instances} timelines, {placements} handover subsets, {checks} prefix checks")

    def test_serial_capacity(self):
        for blocks in range(1, 8):
            for d in (0, 1, 2, 4):
                a = Cover([j*(d+1) for j in range(blocks)], d)
                b = Cover([0]*blocks, d)
                for k in range(blocks+1):
                    self.assertEqual(a.minimum(k), blocks-k)
                    self.assertEqual(b.minimum(k), int(k < blocks))
                self.assertEqual(a.minimum(blocks+50), 0)

    def test_saved_counts(self):
        doc = json.loads((Path(__file__).resolve().parent / "certificate.json").read_bytes())
        self.assertEqual((doc["open_obligations"],doc["unknown_parameters"]), (13,18))
        self.assertEqual(doc["qualification"], "HOLD_NO_GO")
        allowed = [r for r in doc["trials"] if "delays" in r]
        self.assertEqual(len(doc["trials"]), 20)
        self.assertEqual(len(allowed), 12)
        self.assertEqual(sum(t["live"] for t in allowed), 704)
        self.assertEqual(sum(t["live"] for t in doc["trials"]), 1344)
        checks = passes = lost = 0
        for t in allowed:
            for d in t["delays"]:
                checks += d["ready"]["checker_calls"]+d["due"]["checker_calls"]
                passes += d["original_pass"]
                lost += int(d["original_pass"] and d["due"]["single_floor"] < d["baseline_mature"])
                for kind in ["ready","due"]:
                    q = d[kind]["carry_needed_for_at_most"]
                    self.assertTrue(all(i>j for i,j in zip(q,q[1:])))
                    self.assertEqual(q[-1], 0)
        self.assertEqual((checks, passes, lost), (864, 7, 3))

    def test_examples(self):
        examples = json.loads((Path(__file__).resolve().parent / "examples.json").read_bytes())
        for x in examples:
            before, now, later = [x[key] for key in ["original", "immediate", "after_view"]]
            self.assertEqual(before["matured"], later["matured"])
            self.assertEqual(before["deadlines_ns"], later["deadlines_ns"])
            self.assertEqual(now["entry_credit"], 2*len(x["handovers"]))
            self.assertEqual(now["score_floor"], before["score_floor"]-2)
            self.assertEqual(now["violations"], ["DELIVERY_DEADLINE_CENSORED"])
            self.assertLess(x["stop_ns"], now["deadlines_ns"][-1])
            self.assertGreaterEqual(x["stop_ns"], later["deadlines_ns"][-1])

    def test_domain(self):
        for invalid in [([1, 0], 1), ([1.0], 0), ([1, -1], 2), ([0], -1)]:
            with self.assertRaises(ValueError):
                Cover(*invalid)
        with self.assertRaises(ValueError):
            Cover([0], 1).certificate(2)
        with self.assertRaises(ValueError):
            Cover([], 1).minimum(-1)


if __name__ == "__main__":
    unittest.main()

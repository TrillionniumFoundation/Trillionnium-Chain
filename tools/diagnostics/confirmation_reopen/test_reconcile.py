"""Positive, local, synthetic cases. No corpus, signatures, network or database."""
import hashlib
import json
import sys
import unittest
from collections import Counter
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reconcile as audit

BLOCKS = [[f"block{i}", 2 * i, f"root{i}"] for i in range(8)]
PACKETS = [f"wire{i}" for i in range(1, 8)]


def observation(height, generation):
    return dict(included_block="block1", included_height=1, transaction="example",
                genesis="block0", observed_now=100, observed_height=height,
                observed_tip=f"block{height}", active_generation=generation,
                work_delta=f"{2 * (height - 1):0128x}", required_work_delta=f"{12:0128x}",
                depth=height - 1, confirmed=height == 7, finalized=False,
                execution_authority=False, reorged=False)


def projected(stored, active, split=0):
    # Test labels stand for already-projected data, not a chain implementation.
    table = {str(i): [0, "empty"] for i in range(16)}
    table.update(blocks=[stored + 1, str(stored)], kv=[7 + active, str(active)],
                 events=[active, str(split)])
    h = hashlib.sha256(json.dumps(table, sort_keys=True, separators=(",", ":")).encode())
    seq = []
    for i in range(1, active + 1):
        second = split != 0 and i > split
        seq.append([2 if second else 1, i - 1 - (split if second else 0), 1, f"block{i}"])
    return dict(schema="example", raw_sha256="physical-a", tables=table, height=active,
                generation=seq[-1][0] if active else 0, blocks=BLOCKS[:stored + 1],
                events=seq, keys=7 + active, balances=[100], nonces=[int(active > 0)],
                rewards=[], issued=100, active_kv_sha256=f"kv{active}", rows_sha256=h.hexdigest())


def case(count, label):
    partial = projected(count, 0)
    complete = projected(7, 7)
    final = projected(7, 7, count)
    plan = dict(first_observation=observation(7, 1), accepted_prefix=count,
                original_finite_target_met=False, original_second_confirmation_called=False,
                states={"partial": partial, "complete": complete})

    def step(start, end, action, db):
        return dict(exit=0, db=db,
                    result=dict(case=label, start=start, end=end, action=action,
                                recovered=PACKETS[:start], history=PACKETS[:end],
                                initial_obs=[observation(count, 1)] if start == count else [],
                                final_obs=[observation(7, 2)] if end == 7 else []))

    rows = [step(0, count, "stage", dict(partial, raw_sha256="physical-b")),
            step(count, 7, "full", final),
            step(7, 7, "observe", final), step(7, 7, "observe", final)]
    return audit.reconcile(plan, PACKETS, rows)


class PositiveReopen(unittest.TestCase):
    def test_one(self):
        r = case(1, "one")
        self.assertEqual((r["on_reopen"]["depth"], r["suffix_packets"]), (0, 6))
        self.assertTrue(r["staged_rows_equal"])
        self.assertFalse(r["staged_file_equal"])
        self.assertFalse(r["on_reopen"]["confirmed"])
        self.assertTrue(r["after_replay"]["confirmed"])
        self.assertFalse(r["credited_to_original_window"])

    def test_three(self):
        r = case(3, "three")
        self.assertEqual((r["on_reopen"]["depth"], r["suffix_packets"]), (2, 4))
        self.assertEqual(r["on_reopen"]["work_delta"], 4)
        self.assertEqual(r["after_replay"]["work_delta"], 12)
        self.assertFalse(r["original_finite_target_met"])
        self.assertFalse(r["production_authorization"])

    def test_all_single_branch_batches(self):
        counts = Counter()
        for n in range(7):
            for prefix in combinations(range(1, 7), n):
                events = audit.events(BLOCKS, [*prefix, 7])
                self.assertEqual([b for _, _, _, b in events], [b[0] for b in BLOCKS[1:]])
                for i, (g, j, kind, _) in enumerate(events, 1):
                    self.assertEqual(g, 1 + sum(k < i for k in prefix))
                    self.assertEqual(j, i - max([0] + [k for k in prefix if k < i]) - 1)
                    self.assertEqual(kind, 1)
                counts[events[-1][0]] += 1
        self.assertEqual([counts[i] for i in range(1, 8)], [1, 6, 15, 20, 15, 6, 1])


if __name__ == "__main__":
    unittest.main()

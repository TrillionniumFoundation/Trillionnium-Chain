"""Deterministic metadata, erasure-rank, and exact wire accounting checks."""
import json
import unittest
from functools import reduce
from itertools import combinations, permutations
from operator import xor
from pathlib import Path

from fault_domains import audit_release, enumerate_three, plan_three

ROOT = Path(__file__).resolve().parents[2]
VECTOR = ROOT / "formal/pon-nakamoto-v1/vectors/cell-version-content-v2.json"


def multiply(a, b):
    # Carryless polynomial product and long division in the CRS1 field.
    value = reduce(xor, (a << i for i in range(8) if b & (1 << i)), 0)
    while value.bit_length() > 8:
        value ^= 0x11D << (value.bit_length() - 9)
    return value


class Placement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        vector = json.loads(VECTOR.read_text(encoding="utf-8"))
        cls.wire = bytes.fromhex(vector["wire_hex"])
        cls.pin = bytes.fromhex(vector["commitment_sha512"])

    def check(self, plan, losses, per_domain=134976):
        return audit_release(self.wire, self.pin, plan, dict.fromkeys("ABC", per_domain), losses)

    def test_native_generator_all_15_minors(self):
        # erasure.rs:48-58. In characteristic two, determinant signs coincide.
        matrix = ((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1),
                  (27, 28, 18, 20), (28, 27, 20, 18))
        encoded = tuple(reduce(xor, map(multiply, row, (1, 2, 3, 4))) for row in matrix)
        self.assertEqual(encoded, (1, 2, 3, 4, 0x45, 0x5e))
        count = 0
        for block in combinations(matrix, 4):
            det = 0
            for order in permutations(range(4)):
                det ^= reduce(multiply, (row[i] for row, i in zip(block, order)), 1)
            self.assertNotEqual(det, 0)
            count += 1
        self.assertEqual(count, 15)

    def test_six_slots_exact_wire_and_loss(self):
        plan = plan_three(self.wire, self.pin, 1)
        r = self.check(plan, 1, 67488)
        self.assertTrue(r.plan_fits and r.six_slot_shape)
        self.assertEqual((len(r.chunks), r.scenarios_per_chunk), (12, 4))
        self.assertEqual(dict(r.wire_by_domain), dict.fromkeys("ABC", 67488))
        self.assertEqual({c.minimum_distinct for c in r.chunks}, {4})
        two = self.check(plan, 2)
        self.assertFalse(two.recoverable)
        self.assertEqual(two.scenarios_per_chunk, 7)
        self.assertEqual({c.minimum_distinct for c in two.chunks}, {2})

    def test_minimum_replication_for_two_domains(self):
        plan = plan_three(self.wire, self.pin, 2)
        r = self.check(plan, 2)
        self.assertTrue(r.plan_fits)
        self.assertFalse(r.six_slot_shape)
        self.assertEqual(dict(r.wire_by_domain), dict.fromkeys("ABC", 134976))
        self.assertTrue(all((c.copies, c.minimum_distinct) == (12, 4) for c in r.chunks))
        for domain in "ABC":
            caps = dict.fromkeys("ABC", 134976)
            caps[domain] -= 1
            short = audit_release(self.wire, self.pin, plan, caps, 2)
            self.assertEqual(short.over_budget, (domain,))
            self.assertTrue(short.recoverable)
            self.assertFalse(short.plan_fits)

    def test_every_single_removal_breaks_one_chunk(self):
        plan = plan_three(self.wire, self.pin, 2)
        checked = 0
        for key, layout in plan.items():
            for domain, indices in layout.items():
                for i in indices:
                    reduced = tuple(j for j in indices if j != i)
                    variant = {**plan, key: {**layout, domain: reduced}}
                    report = self.check(variant, 2)
                    bad = [chunk for chunk in report.chunks if chunk.minimum_distinct < 4]
                    self.assertEqual([(b.key, b.worst_remaining) for b in bad], [(key, reduced)])
                    self.assertEqual(set(bad[0].worst_lost), set("ABC") - {domain})
                    self.assertTrue(bad[0].all_six_present)
                    checked += 1
        self.assertEqual(checked, 144)

    def test_copies_do_not_add_rank(self):
        plan = plan_three(self.wire, self.pin, 1)
        key = next(iter(plan))
        plan[key] = {"A": (0, 1, 2), "B": (0, 1, 2), "C": (3, 4, 5)}
        failure = self.check(plan, 1).chunks[0]
        self.assertEqual((failure.worst_lost, failure.minimum_distinct), (("C",), 3))
        self.assertTrue(failure.all_six_present)
        plan[key] = dict.fromkeys("ABC", (0, 1, 2, 3))
        # The other eleven chunks are still on the one-loss plan.
        self.assertFalse(self.check(plan, 2).recoverable)
        two = plan_three(self.wire, self.pin, 2)
        two[key] = plan[key]
        four = self.check(two, 2)
        self.assertTrue(four.recoverable)
        self.assertFalse(four.plan_fits)

    def test_four_domains_all_subsets_and_zero_loss(self):
        plan = plan_three(self.wire, self.pin, 1)
        for layout in plan.values():
            layout["D"] = (0, 1, 2, 3)
        caps = dict.fromkeys("ABCD", 134976)
        for count, expected in ((0, 1), (1, 5), (2, 11)):
            r = audit_release(self.wire, self.pin, plan, caps, count)
            self.assertTrue(r.plan_fits)
            self.assertEqual(r.scenarios_per_chunk, expected)
        with self.assertRaisesRegex(ValueError, "loss budget"):
            audit_release(self.wire, self.pin, plan, caps, 3)

    def test_missing_member_and_wrong_scope(self):
        plan = plan_three(self.wire, self.pin, 2)
        del plan[next(iter(plan))]
        r = self.check(plan, 2)
        self.assertFalse(r.plan_fits)
        self.assertEqual((len(r.chunks), r.chunks[0].minimum_distinct), (12, 0))
        with self.assertRaisesRegex(ValueError, "unknown chunk"):
            self.check({**plan, (bytes(32), 0): {}}, 2)
        with self.assertRaisesRegex(ValueError, "TCV2 pin"):
            plan_three(self.wire, bytes(64), 1)
        key = next(iter(plan))
        for invalid in [{"A": (0, 0)}, {"A": (True,)}, {"A": (6,)}, {"D": (0,)}]:
            with self.assertRaises(ValueError):
                self.check({**plan, key: invalid}, 1)

    def test_exhaustive_three_domain_optima(self):
        self.assertEqual(enumerate_three(), {
            1: {"minimum": 6, "at_minimum": 90, "feasible": 103018},
            2: {"minimum": 12, "at_minimum": 2640, "feasible": 9367},
        })


if __name__ == "__main__":
    unittest.main()
